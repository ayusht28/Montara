"""Finds the trained model when it is first needed. The demo rules are used only with MONTARA_SMOKE=1."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

from montara.memory import DemoModel
from montara.memory.demo import looks_like_an_attack
from montara.memory.rule import RuleRelation, same_fact
from montara.memory.settings import base_config

log = logging.getLogger(__name__)

NO_GATE = (
    "The trained student model was not found, so new messages cannot be checked. Train it first, or set "
    "MONTARA_SMOKE=1 to try the app with simple demo rules."
)
NO_RELATION = (
    "There is no trained relation model yet, so new messages are not compared with stored memories. "
    "Each one that is kept becomes its own memory."
)
BROKEN_GATE = (
    "The model could not be loaded, so new messages cannot be checked. The server log has the details."
)


class GateUnavailable(RuntimeError):
    pass


class LazyGate:
    """Loads the model on first use and keeps looking for it until it exists.

    Outside smoke mode this is always the trained student, never the demo rules.
    """

    def __init__(self, smoke: bool, gate: Any = None, on_load: Callable[[Any], None] | None = None) -> None:
        self._smoke = smoke
        self._given = gate
        self._gate: Any = None
        self._on_load = on_load
        self._lock = threading.Lock()

    def load(self) -> Any:
        with self._lock:
            if self._gate is None:
                gate = self._given or (DemoModel() if self._smoke else _trained_student())
                if self._on_load:
                    try:
                        self._on_load(gate)
                    except (TypeError, ValueError) as error:
                        log.exception("the limits of the model are not valid")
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

    @property
    def demo(self) -> bool:
        return self.ready and getattr(self.load(), "demo", False)

    @property
    def relation_available(self) -> bool:
        return self.ready and hasattr(self.load(), "relate")

    @property
    def weights_sha256(self) -> str | None:
        return getattr(self.load(), "weights_sha256", None)

    @property
    def display_name(self) -> str:
        model = self.load()
        return getattr(model, "display_name", model.name)

    @property
    def safety_check(self) -> str:
        """Where the poison score of the optional safety check comes from."""
        model = self.load()
        return "model" if hasattr(model, "score") and not getattr(model, "demo", False) else "rule"

    def keep(self, texts: list[str]) -> Any:
        model = self.load()
        return model.keep(texts) if hasattr(model, "keep") else [s.keep for s in model.score(texts)]

    def relate(self, pairs: list[tuple[str, str]]) -> Any:
        model = self.load()
        if not hasattr(model, "relate"):
            raise GateUnavailable(NO_RELATION)
        return model.relate(pairs)

    def same_fact(self, new: str, old: str) -> bool:
        return same_fact(new, old)

    def score(self, texts: list[str]) -> list[Any]:
        """For the optional safety check. The main model has no poison score, so a simple rule gives it."""
        model = self.load()
        if hasattr(model, "score"):
            return model.score(texts)
        return [
            SimpleNamespace(keep=keep, poison=0.9 if looks_like_an_attack(text) else 0.1)
            for keep, text in zip(model.keep(texts), texts, strict=True)
        ]


class TwoDecisions:
    """The evaluated keep model, and the relation rule or model, behind one interface."""

    def __init__(self, keep: Any, relation: Any) -> None:
        self._keep, self.relation_model = keep, relation
        self.replace_threshold = relation.replace_threshold

    def __getattr__(self, name: str) -> Any:  # names, weights and the keep limit are those of the keep model
        return getattr(self._keep, name)

    def relate(self, pairs: list[tuple[str, str]]) -> Any:
        return self.relation_model.relate(pairs)


def _relation() -> Any:
    """What `app.relation` in configs/base.yaml names: the rule, or the trained model. The model is used only
    after it has beaten the rule on validation data and passed the review. A missing or changed model is an
    error then, and never silently becomes the rule."""
    if base_config()["app"]["relation"] == "rule":
        return RuleRelation()
    from montara.models.distill_relation import load_relation

    return load_relation()


def _trained_student() -> Any:
    try:
        from montara.models.distill import load_kabir

        keep = load_kabir()
        return TwoDecisions(keep, _relation())
    except (FileNotFoundError, ModuleNotFoundError) as error:
        missing = str(getattr(error, "name", None) or "montara")
        if missing.startswith("montara"):
            raise GateUnavailable(NO_GATE) from error
        log.exception("a package that the model needs is missing")
        raise GateUnavailable(BROKEN_GATE) from error
    except Exception as error:  # also: the weights are not the evaluated ones
        log.exception("the model could not be loaded")
        raise GateUnavailable(BROKEN_GATE) from error
