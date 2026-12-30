#!/usr/bin/env python3
"""Commit a list of small finished changes, one commit each. Only Janani runs this.

    python scripts/commit_list.py changes.txt

Each line is: <message> | <path> [<path> ...]
A change is refused if it is empty, only whitespace, over 50 MB, or a file type that must stay local.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRAILER = "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
MESSAGE = re.compile(r"(wip|feat|fix|test|docs|refactor|perf|build|chore|style)(\([a-z0-9-]+\))?: \S.{5,}")
FORBIDDEN = re.compile(
    r"(^|/)(\.env[^/]*|\.venv|node_modules|\.cache|checkpoints)(/|$)"
    r"|^data/(raw|processed|heldout|runtime)/|\.(safetensors|onnx|pt|pth|bin|db|jsonl|pem|key)$"
)
SECRET = re.compile(
    rb"hf_[A-Za-z0-9]{30,}|gh[pousr]_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9_-]{30,}|BEGIN [A-Z ]*PRIVATE KEY"
)
ALLOWED_JSONL = "results/final/predictions/"  # scores and labels only, no message text


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True).stdout


def commit(message: str, paths: list[str]) -> str:
    if not MESSAGE.fullmatch(message):
        return "message must look like 'feat(memory): add quarantine release'"
    git("add", "--", *paths)
    names = [n for n in git("diff", "--cached", "--name-only", "-z").decode().split("\0") if n]
    problem = None
    if bad := [n for n in names if FORBIDDEN.search(n) and not n.startswith(ALLOWED_JSONL)]:
        problem = f"must stay local: {bad}"
    elif big := [n for n in names if (ROOT / n).exists() and (ROOT / n).stat().st_size > 50 * 1024 * 1024]:
        problem = f"over 50 MB: {big}"
    elif not names:
        problem = "nothing changed"
    elif not git("diff", "--cached", "-w", "--ignore-blank-lines", "--binary").strip():
        problem = "only whitespace changed"
    elif SECRET.search(git("diff", "--cached")):
        problem = "looks like it contains a secret"
    if problem:
        git("reset", "-q", "--", *paths)
        return problem
    git("commit", "-q", "-m", message, "-m", TRAILER)
    return ""


def main() -> int:
    if git("diff", "--cached", "--name-only").strip():
        sys.exit("something is already staged; commit or unstage it first")
    refused = 0
    for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        message, _, paths = line.partition("|")
        problem = commit(message.strip(), paths.split())
        refused += bool(problem)
        print(f"{'REFUSED' if problem else 'ok     '} {message.strip()}{': ' + problem if problem else ''}")
    print(f"commits so far: {git('rev-list', '--count', 'HEAD').decode().strip()}")
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main())
