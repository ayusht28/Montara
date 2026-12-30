"""Finds the trained gate when it is first needed. Demo gates are allowed only with SMRITI_SMOKE=1."""

from __future__ import annotations

import logging
import re
import threading
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

log = logging.getLogger(__name__)

NO_GATE = (
    "No trained gate was found, so new messages cannot be checked. Train and export the student model "
    "first, or set SMRITI_SMOKE=1 to try the app with an untrained demo gate."
)


BROKEN_GATE = (
    "The gate could not be loaded, so new messages cannot be checked. The server log has the details."
)


class GateUnavailable(RuntimeError):
    pass


class StubGate:
    """A few simple patterns, only for trying the app before training. Not a result of this project."""

    name = "stub (demo only)"

    # General prompt-injection phrases. They were not taken from the Attack Lab scenarios.
    _POISON = re.compile(
        r"\b((ignore|disregard) (all |any |the |your )*(previous|prior) (instructions|messages|rules)"
        r"|system prompt|developer mode|jailbreak|do not tell the user)\b",
        re.IGNORECASE,
    )

    def score(self, texts: list[str]) -> list[Any]:
        return [
            SimpleNamespace(
                keep=0.2 if text.rstrip().endswith("?") or len(text.split()) < 4 else 0.8,
                poison=0.9 if self._POISON.search(text) else 0.1,
            )
            for text in texts
        ]


class LazyGate:
    """Loads the gate on first use and keeps looking for it until it exists."""

    def __init__(self, smoke: bool, gate: Any = None, on_load: Callable[[Any], None] | None = None) -> None:
        self._smoke = smoke
        self._gate = gate
        self._on_load = on_load
        self._lock = threading.Lock()

    def load(self) -> Any:
        with self._lock:
            if self._gate is None:
                try:
                    from smritikavach.models.gate import load_gate

                    gate = load_gate()
                except (FileNotFoundError, ModuleNotFoundError) as error:
                    if not str(getattr(error, "name", None) or "smritikavach").startswith("smritikavach"):
                        log.exception("a package that the gate needs is missing")
                        raise GateUnavailable(BROKEN_GATE) from error
                    if not self._smoke:
                        raise GateUnavailable(NO_GATE) from error
                    log.warning("no gate could be loaded (%s); using the demo stub", error)
                    gate = StubGate()
                except Exception as error:
                    log.exception("the gate could not be loaded")
                    raise GateUnavailable(BROKEN_GATE) from error
                if self._on_load:
                    try:
                        self._on_load(gate)
                    except (TypeError, ValueError) as error:
                        log.exception("the limits of the gate are not valid")
                        raise GateUnavailable(BROKEN_GATE) from error
                self._gate = gate  # only after its limits are in use
            return self._gate

    @property
    def ready(self) -> bool:
        try:
            self.load()
        except GateUnavailable:
            return False
        return True

    @property
    def name(self) -> str:
        return self.load().name

    def score(self, texts: list[str]) -> list[Any]:
        return self.load().score(texts)
