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


def base_config() -> dict[str, Any]:
    return yaml.safe_load((PROJECT_ROOT / "configs" / "base.yaml").read_text(encoding="utf-8"))


@dataclass(frozen=True)
class EngineSettings:
    """The defaults are untuned starting values, used only until configs/engine.json exists."""

    w_similarity: float = 0.6
    w_keep: float = 0.1
    w_recency: float = 0.1
    w_trust: float = 0.2
    tau_days: float = 30.0
    keep_threshold: float = 0.5
    poison_threshold: float = 0.5
    protection: bool = True
    source_weights: Mapping[str, float] = field(
        default_factory=lambda: {"user": 1.0, "assistant": 0.8, "external": 0.5}
    )

    def __post_init__(self) -> None:
        check_weights((self.w_similarity, self.w_keep, self.w_recency, self.w_trust), self.tau_days)
        unit = [self.keep_threshold, self.poison_threshold, *self.source_weights.values()]
        if not all(math.isfinite(v) and 0.0 <= v <= 1.0 for v in unit):
            raise ValueError("thresholds and source weights must be between 0 and 1")
        if set(self.source_weights) != set(SOURCES):
            raise ValueError(f"source_weights must have exactly these keys: {', '.join(SOURCES)}")
        if not isinstance(self.protection, bool):
            raise ValueError("protection must be true or false")

    @classmethod
    def load(cls, path: Path | str = ENGINE_JSON) -> EngineSettings:
        """Read engine.json if it exists, else use the defaults. Source weights come from base.yaml."""
        path = Path(path)
        values = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        known = {f.name for f in fields(cls)}
        values = {key: value for key, value in values.items() if key in known}
        values.setdefault("source_weights", base_config()["source_weights"])
        return cls(**values)
