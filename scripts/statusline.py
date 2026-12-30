#!/usr/bin/env python3
"""Status line for this project only: shows Claude usage and saves it to .cache/usage.json.

Claude Code sends JSON on stdin. Any value may be missing; then it is shown as "?" and nothing is made up.
A reply without usage values never overwrites the last real ones.
"""

import json
import os
import sys
import time
from pathlib import Path

TARGET = Path(__file__).resolve().parent.parent / ".cache/usage.json"
WINDOWS = {"five_hour": "5h", "seven_day": "week"}


def number(value: object) -> float | None:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None


def read_limits(data: object) -> dict:
    limits = data.get("rate_limits") if isinstance(data, dict) else None
    out = {}
    for name in WINDOWS:
        window = limits.get(name) if isinstance(limits, dict) else None
        window = window if isinstance(window, dict) else {}
        out[name] = {
            "used_percentage": number(window.get("used_percentage")),
            "resets_at": window.get("resets_at"),
        }
    return out


def save(limits: dict, target: Path = TARGET) -> bool:
    if all(window["used_percentage"] is None for window in limits.values()):
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(f".{os.getpid()}.tmp")
    temporary.write_text(json.dumps({"saved_at": time.time(), **limits}) + "\n", encoding="utf-8")
    temporary.replace(target)
    return True


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = {}
    limits = read_limits(data)
    try:
        save(limits)
    except OSError:
        pass  # the status line must never break the session
    parts = []
    for name, label in WINDOWS.items():
        used = limits[name]["used_percentage"]
        parts.append(f"{label} {'?' if used is None else f'{used:.0f}%'}")
    print("SmritiKavach | usage: " + " | ".join(parts))


if __name__ == "__main__":
    main()
