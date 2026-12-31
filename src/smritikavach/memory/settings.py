"""Engine settings. The tuned values come from configs/engine.json."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

import yaml

from .ranking import check_weights

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ENGINE_JSON = PROJECT_ROOT / "configs" / "engine.json"
SOURCES = ("user", "assistant", "external")
# These may be missing in engine.json. Every other value is tuned, or fixed together with the tuned ones.
OPTIONAL = {
    "protection", "source_weights", "relation", "versions", "consolidation", "forgetting",
    "max_candidates", "forget_after_days", "forget_keep_below",
}  # fmt: skip


def base_config() -> dict[str, Any]:
    return yaml.safe_load((PROJECT_ROOT / "configs" / "base.yaml").read_text(encoding="utf-8"))


@dataclass(frozen=True)
class EngineSettings:
    """The defaults are untuned starting values, used only until configs/engine.json exists.

    Switches for the ablations:
    - relation: off = every message that is kept becomes its own memory;
    - versions: off = searches ignore all dates and see only active memories, as if a replaced memory had
      been overwritten (it is still stored);
    - consolidation: off = SAME and ADDS_DETAIL messages become their own memories, without a link;
    - forgetting: off = `forget` archives nothing.
    `protection` is the optional safety check (quarantine and trust weight).
    """

    w_similarity: float = 0.6
    w_keep: float = 0.1
    w_recency: float = 0.1
    w_trust: float = 0.2
    tau_days: float = 30.0
    keep_threshold: float = 0.5
    poison_threshold: float = 0.5
    protection: bool = False
    replace_threshold: float = 0.5  # REPLACES needs at least this probability
    similarity_floor: float = 0.3  # less similar memories are not compared with a new message
    max_candidates: int = 5
    forget_after_days: float = 180.0
    forget_keep_below: float = 0.6
    relation: bool = True
    versions: bool = True
    consolidation: bool = True
    forgetting: bool = True
    source_weights: Mapping[str, float] = field(
        default_factory=lambda: {"user": 1.0, "assistant": 0.8, "external": 0.5}
    )

    def __post_init__(self) -> None:
        check_weights((self.w_similarity, self.w_keep, self.w_recency, self.w_trust), self.tau_days)
        unit = [
            self.keep_threshold,
            self.poison_threshold,
            self.replace_threshold,
            self.similarity_floor,
            self.forget_keep_below,
            *self.source_weights.values(),
        ]
        if not all(math.isfinite(v) and 0.0 <= v <= 1.0 for v in unit):
            raise ValueError("thresholds, limits and source weights must be between 0 and 1")
        if set(self.source_weights) != set(SOURCES):
            raise ValueError(f"source_weights must have exactly these keys: {', '.join(SOURCES)}")
        for name in ("protection", "relation", "versions", "consolidation", "forgetting"):
            if not isinstance(getattr(self, name), bool):
                raise ValueError(f"{name} must be true or false")
        if type(self.max_candidates) is not int or not 1 <= self.max_candidates <= 50:
            raise ValueError("max_candidates must be a whole number from 1 to 50")
        if not 0 < self.forget_after_days <= 36500:
            raise ValueError("forget_after_days must be more than 0 and at most 36500")

    @classmethod
    def load(cls, path: Path | str | None = ENGINE_JSON) -> EngineSettings:
        """Read engine.json if it exists, else use the defaults (always with None). Source weights come
        from base.yaml."""
        path = Path(path) if path is not None and Path(path).exists() else None
        values = json.loads(path.read_text(encoding="utf-8")) if path else {}
        known = {f.name for f in fields(cls)}
        missing = known - OPTIONAL - set(values)
        if path and missing:  # never mix tuned values with untuned defaults
            raise ValueError(f"{path.name} has no value for: {', '.join(sorted(missing))}")
        values = {key: value for key, value in values.items() if key in known}
        values.setdefault("source_weights", base_config()["source_weights"])
        return cls(**values)
