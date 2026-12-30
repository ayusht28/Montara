"""Freeze data files by SHA-256 in data/frozen_hashes.json, or check them with --verify.

Held-out files are hashed as bytes only; nothing in them is parsed or shown. An existing record is never
replaced
unless --force is given (then the reason belongs in DECISIONS.md).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from smritikavach.data.common import ROOT, SPLIT_FILES, sha256, write_json


def data_files(root: Path) -> list[Path]:
    wanted = [
        root / "data/processed" / f"{p}{n}.jsonl"
        for n in SPLIT_FILES.values()
        for p in ("", "attacks_", "questions_", "provenance_")
    ]
    if missing := [str(p) for p in wanted if not p.exists()]:
        raise SystemExit(f"cannot freeze, missing: {missing}")
    return sorted(wanted + list((root / "data/heldout").glob("*.jsonl")))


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
    if old is not None and old != now and not args.force:
        print("frozen hashes exist and differ. Use --force only with a reason recorded in DECISIONS.md.")
        return 1
    write_json(target, now)
    held = sum(k.startswith("data/heldout/") for k in now)
    print(f"froze {len(now)} files ({held} heldout) in {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
