#!/usr/bin/env python3
"""Run one long, resumable job, and pause it when power is unsafe (macOS).

    python scripts/run_long.py --name training -- .venv/bin/python -m smritikavach.models.run_all

Safe power means mains power and a battery of at least 30%. When that stops being true, the job
gets SIGTERM, which must make it save a checkpoint and exit. The same command is started again when
power returns, so the job must resume by itself. Only one long job can run at a time.
"""

from __future__ import annotations

import argparse
import fcntl
import re
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIN_BATTERY = 30
CHECK_SECONDS = 30
CHECKPOINT_GRACE = 300


def parse_power(text: str) -> tuple[bool, int | None]:
    percent = re.search(r"(\d+)%", text)
    return "'AC Power'" in text, int(percent.group(1)) if percent else None


def power_problem() -> str | None:
    """Return why it is unsafe to run, or None. Unknown power counts as unsafe."""
    try:
        text = subprocess.run(
            ["pmset", "-g", "batt"], capture_output=True, text=True, timeout=10
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return "power status could not be read"
    on_mains, percent = parse_power(text)
    if not on_mains:
        return f"not on mains power (battery {percent}%)"
    if percent is not None and percent < MIN_BATTERY:
        return f"battery is {percent}%, below {MIN_BATTERY}%"
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("give a command after --")

    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)
    lock = (logs / "long_job.lock").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("Another long job is already running.", file=sys.stderr)
        return 75

    def say(message: str) -> None:
        line = f"{datetime.now().isoformat(timespec='seconds')} [{args.name}] {message}"
        print(line, flush=True)
        with (logs / "long_jobs.log").open("a") as handle:
            handle.write(line + "\n")

    child: subprocess.Popen | None = None

    def stop_child() -> None:
        if child and child.poll() is None:
            child.send_signal(signal.SIGTERM)
            try:
                child.wait(timeout=CHECKPOINT_GRACE)
            except subprocess.TimeoutExpired:
                say("job did not stop in time; killed. It will resume from its last checkpoint")
                child.kill()
                child.wait()

    def on_signal(signum: int, _frame: object) -> None:
        say(f"launcher got signal {signum}; stopping the job")
        stop_child()
        sys.exit(128 + signum)

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    waiting = False
    while True:
        if problem := power_problem():
            if not waiting:
                say(f"PAUSED: {problem}")
                waiting = True
            time.sleep(CHECK_SECONDS)
            continue
        waiting = False
        say("START " + " ".join(command))
        with (logs / f"{args.name}.log").open("a") as output:
            child = subprocess.Popen(
                ["caffeinate", "-i", *command], cwd=ROOT, stdout=output, stderr=subprocess.STDOUT
            )
            while child.poll() is None:
                time.sleep(CHECK_SECONDS if child.poll() is None else 0)
                if child.poll() is None and (problem := power_problem()):
                    say(f"PAUSING: {problem}")
                    stop_child()
                    break
            else:
                code = child.returncode
                say(f"FINISHED with exit code {code}")
                return code


if __name__ == "__main__":
    sys.exit(main())
