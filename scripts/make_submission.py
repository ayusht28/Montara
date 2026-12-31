#!/usr/bin/env python3
"""Make the folder submission/: python scripts/make_submission.py --review reviews/<file>.md

It holds the documents, the source code, the built dashboard and the evaluated Kabir model, so the demo runs
from it. The old folder is replaced only when the new one is complete. The review file must hold the line
"VERDICT: PASS" or "VERDICT: PASS WITH GAPS"; without --review the folder is marked as not reviewed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "submission"
DOCUMENTS = (
    "docs/report.docx",
    "docs/slides.pptx",
    "docs/paper.tex",
    "docs/VIVA_GUIDE.md",
    "docs/DEMO_SCRIPT.md",
)
VERDICT = re.compile(r"(?m)^VERDICT: (PASS WITH GAPS|PASS)\s*$")


def verdict_of(review: Path | None) -> str:
    if review is None:
        return "not reviewed yet"
    found = VERDICT.findall(review.read_text(encoding="utf-8"))
    if not found:
        sys.exit(f"{review} has no line 'VERDICT: PASS' or 'VERDICT: PASS WITH GAPS'")
    return f"{found[-1]} ({review.name})"


def tracked_files() -> list[str]:
    done = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True)
    return [name for name in done.stdout.split("\0") if name and (ROOT / name).is_file()]


def evaluated_model() -> list[str]:
    """The files the app needs: the frozen choice and the student that was tested."""
    frozen = ROOT / "results/validation/distill/frozen.json"
    if not frozen.exists():
        return []
    seed = json.loads(frozen.read_text())["app_seed"]
    folder = ROOT / f"checkpoints/distill/kabir/seed{seed}"
    return [str(p.relative_to(ROOT)) for p in sorted(folder.iterdir()) if p.is_file()]


def copy(names: list[str], target: Path) -> None:
    for name in names:
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target / name)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--review", type=Path)
    verdict = verdict_of(parser.parse_args().review)
    missing = [n for n in (*DOCUMENTS, "READ_ME_FIRST.md") if not (ROOT / n).exists()]
    if not (ROOT / "dashboard/dist/index.html").exists():
        missing.append("dashboard/dist (run npm run build in dashboard)")
    if missing:
        sys.exit(f"not made, because these are missing: {missing}")
    new = ROOT / "submission.new"
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir()
    for name in DOCUMENTS:
        shutil.copy2(ROOT / name, new / Path(name).name)
    shutil.copy2(ROOT / "READ_ME_FIRST.md", new / "READ_ME_FIRST.md")
    code = new / "code"
    copy(tracked_files(), code)
    copy(evaluated_model(), code)
    shutil.copytree(ROOT / "dashboard/dist", code / "dashboard/dist", dirs_exist_ok=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout
    files = sorted(p for p in new.rglob("*") if p.is_file())
    lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(new)}" for p in files]
    (new / "CHECKSUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (new / "VERSION.txt").write_text(f"commit {commit.strip()}\nreview: {verdict}\n", encoding="utf-8")
    old = ROOT / "submission.old"
    shutil.rmtree(old, ignore_errors=True)
    if TARGET.exists():
        TARGET.rename(old)
    new.rename(TARGET)
    shutil.rmtree(old, ignore_errors=True)
    size = sum(p.stat().st_size for p in files) / 1e6
    print(f"submission/ is ready: {len(files)} files, {size:.0f} MB, review: {verdict}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
