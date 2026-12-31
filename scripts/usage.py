#!/usr/bin/env python3
"""Usage rules of this project (PROJECT.md, "Usage rule").

    python scripts/usage.py          print usage and what is allowed now
    python scripts/usage.py --wait   exit 2 minutes after the 5-hour limit resets

Exit codes: 0 work normally, 10 small tasks only (80%), 20 stop (90%), 30 weekly limit at 100%,
40 usage unknown: use the backup rule (save and commit after every small task).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

USAGE = Path(__file__).resolve().parent.parent / ".cache/usage.json"
FRESH_SECONDS = 600
SMALL_ONLY, STOP = 80, 90
WEEKLY_STOP = 100  # user rule of 2026-12-31
AFTER_RESET = 120
FALLBACK_CLOCK = (2, 52)  # 2:52 in the morning, given by the user


def load(path: Path = USAGE) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data.get("saved_at"), int | float) else None
    except (OSError, ValueError, AttributeError):
        return None


def reset_time(value: object) -> float | None:
    """Accept seconds, milliseconds or ISO text."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int | float):
        return value / 1000 if value > 1e11 else float(value)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def percent(data: dict, name: str, now: float) -> float | None:
    """Usage of one window; a window that has already reset is unknown, not old usage."""
    window = data.get(name) or {}
    reset = reset_time(window.get("resets_at"))
    return None if reset is not None and reset <= now else window.get("used_percentage")


def decide(data: dict | None, now: float) -> tuple[int, str]:
    if data is None or now - data["saved_at"] > FRESH_SECONDS:
        return 40, "usage unknown or old: backup rule, commit after every small task"
    five, week = percent(data, "five_hour", now), percent(data, "seven_day", now)
    text = (
        f"5-hour {'?' if five is None else f'{five:.0f}%'}, weekly {'?' if week is None else f'{week:.0f}%'}"
    )
    if week is not None and week >= WEEKLY_STOP:
        return 30, f"{text}: weekly limit, save, commit and tell the user"
    if five is None:
        return 40, f"{text}: 5-hour usage unknown, backup rule"
    if five >= STOP:
        return 20, f"{text}: stop, save and wait for the reset"
    if five >= SMALL_ONLY:
        return 10, f"{text}: small tasks only"
    return 0, f"{text}: work normally"


def wake_time(data: dict | None, now: float) -> float:
    reset = reset_time(((data or {}).get("five_hour") or {}).get("resets_at"))
    if reset is not None and reset > now - AFTER_RESET:
        return reset + AFTER_RESET
    here = datetime.fromtimestamp(now)
    clock = here.replace(hour=FALLBACK_CLOCK[0], minute=FALLBACK_CLOCK[1], second=0, microsecond=0)
    return (clock if clock > here else clock + timedelta(days=1)).timestamp()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--wait", action="store_true")
    if not parser.parse_args().wait:
        code, text = decide(load(), time.time())
        print(text)
        return code
    wake = wake_time(load(), time.time())
    print(f"waiting until {datetime.fromtimestamp(wake):%Y-%m-%d %H:%M:%S}", flush=True)
    while time.time() < wake:  # the wall clock, so that a sleeping laptop does not delay it
        time.sleep(30)
    print("the limit has reset: read STATE.md and PROGRESS.md, then continue")
    return 0


if __name__ == "__main__":
    sys.exit(main())
