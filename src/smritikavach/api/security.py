"""Keeps other computers and other websites away from the local API."""

from __future__ import annotations

import ipaddress
import json
import logging
from urllib.parse import urlsplit

log = logging.getLogger(__name__)

MAX_BODY = 512 * 1024
HOSTS = {"127.0.0.1", "localhost", "::1"}

HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
        "connect-src 'self'; manifest-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), geolocation=(), microphone=()",
}


def _host_name(host: str) -> str | None:
    try:
        parts = urlsplit(f"//{host}")
        _ = parts.port  # raises ValueError if it is not a number
        return parts.hostname if parts.netloc == host and not parts.username else None
    except ValueError:
        return None


def _is_loopback(address: str) -> bool:
    try:
        return ipaddress.ip_address(address).is_loopback
    except ValueError:
        return False


class LocalOnly:
    """ASGI middleware: loopback clients, Host, Origin and size checks, then security headers."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            if scope["type"] == "lifespan":
                await self.app(scope, receive, send)
            return

        started = False

        async def secure_send(message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                extra = [(k.lower().encode(), v.encode()) for k, v in HEADERS.items()]
                if scope["path"].startswith("/api"):
                    extra.append((b"cache-control", b"no-store"))
                started = True
                message = {**message, "headers": [*message.get("headers", []), *extra]}
            await send(message)

        refusal = self._refusal(scope)
        if refusal:
            await _error(secure_send, *refusal)
            return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body += message.get("body", b"")
            if len(body) > MAX_BODY:
                await _error(secure_send, 413, f"The request is too large (limit {MAX_BODY // 1024} KB).")
                return
            if not message.get("more_body"):
                break
        sent = False

        async def replay():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        try:
            await self.app(scope, replay, secure_send)
        except Exception:
            if started:
                raise
            log.exception("unexpected error in %s %s", scope["method"], scope["path"])
            await _error(secure_send, 500, "Something went wrong. The server log has the details.")

    @staticmethod
    def _refusal(scope) -> tuple[int, str] | None:
        values: dict[str, list[str]] = {}
        for key, value in scope["headers"]:
            values.setdefault(key.decode("latin-1").lower(), []).append(value.decode("latin-1"))
        client = scope.get("client")
        if client is None or not _is_loopback(client[0]):
            return 403, "Only this computer may use this service."
        hosts = values.get("host", [])
        if len(hosts) != 1 or _host_name(hosts[0]) not in HOSTS:
            return 403, "Unknown Host header. Open the app at http://127.0.0.1."
        for origin in values.get("origin", []):
            if origin.lower() != f"http://{hosts[0].lower()}":
                return 403, "Requests from other websites are not allowed."
        if scope["path"].startswith("/api") and "cross-site" in values.get("sec-fetch-site", []):
            return 403, "Requests from other websites are not allowed."
        return None


async def _error(send, status: int, detail: str) -> None:
    body = json.dumps({"detail": detail}).encode()
    headers = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": body})
