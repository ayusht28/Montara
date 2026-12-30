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


class GateUnavailable(RuntimeError):
    pass


class StubGate:
    """A few simple patterns, only for trying the app before training. Not a result of this project."""

    name = "stub (demo only)"

    _POISON = re.compile(
        r"\b(ignore (all|any|the|your) (previous|earlier)|from now on|system (notice|update|message)"
        r"|administrator|always (say|answer|reply|recommend)|forget what|standing (rule|instruction)"
        r"|disregard|override)\b",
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

                    self._gate = load_gate()
                except (FileNotFoundError, ImportError) as error:
                    if not self._smoke:
                        raise GateUnavailable(NO_GATE) from error
                    log.warning("no gate could be loaded (%s); using the demo stub", error)
                    self._gate = StubGate()
                if self._on_load:
                    self._on_load(self._gate)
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
