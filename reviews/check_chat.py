#!/usr/bin/env python3
"""Runs reviews/chat_40.json in the real app and checks every expectation.

    . scripts/env.sh; .venv/bin/python reviews/check_chat.py [--out FILE] [--only-check]
"""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TALKS = ROOT / "reviews" / "chat_40.json"


def plain(text: str) -> str:
    return " ".join(text.replace("\u2019", "'").lower().split())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "reviews" / "chat_40_run1.json")
    parser.add_argument("--only-check", action="store_true", help="check saved answers, do not run the app")
    args = parser.parse_args()
    print("SHA-256", hashlib.sha256(TALKS.read_bytes()).hexdigest(), flush=True)
    if not args.only_check:
        args.out.unlink(missing_ok=True)
        command = [sys.executable, "scripts/talk.py", "--file", str(TALKS), "--out", str(args.out)]
        subprocess.run(command, cwd=ROOT, check=True)
    talks, done = json.loads(TALKS.read_text()), json.loads(args.out.read_text())
    if [{k: t[k] for k in ("name", "say", "expect")} for t in done] != talks:
        print("The saved answers are not from this list of conversations")
        return 2
    passed = 0
    for number, item in enumerate(done, 1):
        broken = []
        if len(item["answers"]) != len(item["say"]):
            broken.append("  not every message has an answer")
        for want in item["expect"]:
            answer = item["answers"][want["turn"] - 1]
            missing = [s for s in want["all"] if plain(s) not in plain(answer)]
            wrong = [s for s in want["none"] if plain(s) in plain(answer)]
            if missing or wrong or not answer.strip():
                said = item["say"][want["turn"] - 1]
                broken.append(f"  > {said}\n    {answer!r}\n    missing {missing}, must not contain {wrong}")
        passed += not broken
        print(f"{'FAIL' if broken else 'pass'} {number:2} {item['name']}")
        print("\n".join(broken) + "\n" if broken else "", end="")
    print(f"\n{passed} of {len(done)} conversations passed ({100 * passed / len(done):.1f}%)")
    return 0 if passed == len(done) else 1


if __name__ == "__main__":
    sys.exit(main())
