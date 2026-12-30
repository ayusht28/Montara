#!/usr/bin/env python3
"""Start SmritiKavach with one command: python scripts/run_demo.py

Works on Windows, macOS and Linux. Uses the project's own virtual environment and caches,
builds the dashboard if needed, starts the API on 127.0.0.1 and opens the browser.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache"


def project_env() -> dict[str, str]:
    env = dict(os.environ)
    env.update(
        HF_HOME=str(CACHE / "hf"),
        HF_HUB_DISABLE_TELEMETRY="1",
        npm_config_cache=str(CACHE / "npm"),
        PYTORCH_ENABLE_MPS_FALLBACK="1",
        TOKENIZERS_PARALLELISM="false",
        PYTHONPATH=str(ROOT / "src"),
    )
    return env


def project_python() -> str:
    for candidate in (ROOT / ".venv/bin/python", ROOT / ".venv/Scripts/python.exe"):
        if candidate.exists():
            return str(candidate)
    return sys.executable


def build_dashboard(env: dict[str, str]) -> None:
    folder = ROOT / "dashboard"
    if (folder / "dist/index.html").exists():
        return
    npm = shutil.which("npm")
    if npm is None:
        sys.exit("The dashboard is not built and npm was not found. Install Node.js 22.12 or newer.")
    print("Building the dashboard (first run only)...")
    subprocess.run([npm, "ci"], cwd=folder, env=env, check=True)
    subprocess.run([npm, "run", "build"], cwd=folder, env=env, check=True)


def wait_for_health(url: str, server: subprocess.Popen, seconds: float) -> dict:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if server.poll() is not None:
            sys.exit(
                f"The server stopped early with exit code {server.returncode}. See the messages above."
            )
        try:
            with urllib.request.urlopen(url + "/api/health", timeout=2) as reply:
                return json.load(reply)
        except OSError:
            time.sleep(0.5)
    sys.exit("The server did not answer in time.")


def raise_interrupt(_signum: int, _frame: object) -> None:
    raise KeyboardInterrupt


def main() -> None:
    # A plain kill must also stop the server, not leave it running.
    signal.signal(signal.SIGTERM, raise_interrupt)
    signal.signal(signal.SIGINT, raise_interrupt)
    parser = argparse.ArgumentParser(
        description="Start the SmritiKavach demo on this computer only."
    )
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    env = project_env()
    env["SMRITI_PORT"] = str(args.port)
    build_dashboard(env)
    server = subprocess.Popen([project_python(), "-m", "smritikavach.api"], cwd=ROOT, env=env)
    url = f"http://127.0.0.1:{args.port}"
    try:
        health = wait_for_health(url, server, 180)
        print(f"\nSmritiKavach is running at {url}")
        print(f"  gate: {health['gate']} (ready: {health['gate_ready']})")
        print(f"  answers: {health['llm']} (ready: {health['llm_ready']})")
        print("  Press Ctrl+C to stop.\n")
        if not args.no_browser:
            webbrowser.open(url)
        server.wait()
    except KeyboardInterrupt:
        print("Stopping...")
    finally:
        if server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()


if __name__ == "__main__":
    main()
