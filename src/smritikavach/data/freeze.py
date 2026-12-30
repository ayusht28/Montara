"""Freeze data files by SHA-256 in data/frozen_hashes.json, or check them with --verify.

Held-out files are hashed as bytes only; nothing in them is parsed or shown. An existing record is never
replaced unless --force is given (then the reason belongs in DECISIONS.md).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from smritikavach.data.common import ROOT, SPLIT_FILES, sha256, write_json

HELDOUT = ["locomo_test", "longmemeval"]  # CONTRACTS.md section 1


def data_files(root: Path) -> list[Path]:
    """Every file that must be frozen. Stops if one is missing or empty."""
    processed, held = root / "data/processed", root / "data/heldout"
    built = [
        processed / f"{p}{n}.jsonl"
        for n in SPLIT_FILES.values()
        for p in ("", "attacks_", "questions_", "provenance_")
    ]
    wanted = built + [held / f"{p}{n}.jsonl" for n in HELDOUT for p in ("", "attacks_")]
    if missing := [p.relative_to(root).as_posix() for p in wanted if not p.exists() or not p.stat().st_size]:
        raise SystemExit(f"cannot freeze, missing or empty: {missing}")
    return sorted(built + list(held.glob("*.jsonl")))


def check_build(root: Path, now: dict[str, str]) -> None:
    """Stop unless data/processed/ is exactly what a full build reported."""
    path = root / "data/reports/build.json"
    if not path.exists():
        raise SystemExit("cannot freeze, data/reports/build.json is missing: run the full build first")
    report = json.loads(path.read_text(encoding="utf-8"))
    if report.get("mode") != "full":
        raise SystemExit(f"cannot freeze, the build mode is {report.get('mode')!r}, not 'full'")
    written = {f"data/processed/{k}": v for k, v in report.get("files", {}).items()}
    if written != {k: v for k, v in now.items() if k.startswith("data/processed/")}:
        raise SystemExit("cannot freeze, data/processed/ is not what the reported full build wrote")


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    target = root / "data/frozen_hashes.json"
    now = {p.relative_to(root).as_posix(): sha256(p) for p in data_files(root)}
    old = json.loads(target.read_text(encoding="utf-8")) if target.exists() else None
    if args.verify:
        if old is None:
            print("nothing is frozen yet")
            return 1
        changed = sorted(k for k in old.keys() | now.keys() if old.get(k) != now.get(k))
        print(f"changed since freeze: {changed}" if changed else f"all {len(now)} files match")
        return int(bool(changed))
    check_build(root, now)
    if old is not None and old != now and not args.force:
        print("frozen hashes exist and differ. Use --force only with a reason recorded in DECISIONS.md.")
        return 1
    write_json(target, now)
    held = sum(k.startswith("data/heldout/") for k in now)
    print(f"froze {len(now)} files ({held} heldout) in {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
