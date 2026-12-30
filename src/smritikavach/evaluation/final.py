"""The final test, run once: python -m smritikavach.evaluation.final

It refuses to start unless configs/frozen.json exists and is committed, and every frozen hash (settings,
gates, test data and heldout data) still matches. An interrupted run continues with the same command.
A finished run is repeated only with --rerun-reason "..."; the reason is stored, and belongs in
DECISIONS.md too. `--check` runs the checks only.
"""

from __future__ import annotations

import argparse
import subprocess
import sys

from ..models.common import (
    git_state,
    now_iso,
    project_root,
    read_json,
    sha256_file,
    stage_dir,
    write_json,
)
from . import ablation, adaptive, efficiency, gate_quality, retrieval, security
from .context import open_context
from .data import FILES, STAGES, Permit
from .freeze import frozen_path, gate_hashes

STEPS = {  # efficiency is last: it needs mains power, and stopping there keeps all other results
    "gate_quality": gate_quality.run,
    "retrieval": retrieval.run,
    "security": security.run,
    "ablation": ablation.run,
    "adaptive": adaptive.run,
    "efficiency": efficiency.run,
}


class NotReady(RuntimeError):
    """The final test may not start."""


def required_data() -> list[str]:
    names = []
    for bundle in STAGES["final"]:
        stem, heldout = FILES[bundle]
        names += [f"data/processed/{n}{stem}.jsonl" for n in ("", "attacks_", "questions_")]
        names += [f"data/heldout/{n}{heldout}.jsonl" for n in ("", "attacks_")]
    return names


def preflight() -> Permit:
    """Check everything and return the permit that unlocks heldout data."""
    root = project_root()
    if not frozen_path().exists():
        raise NotReady("configs/frozen.json does not exist; freeze the settings first")
    frozen = read_json(frozen_path())
    for name, expected in frozen["files"].items():
        if not (root / name).exists() or sha256_file(root / name) != expected:
            raise NotReady(f"{name} changed after the settings were frozen")
    data = read_json(root / "data/frozen_hashes.json")
    missing = [name for name in required_data() if name not in data]
    if missing:
        raise NotReady(f"no frozen hash for: {', '.join(missing)}")
    for name, expected in data.items():
        if not (root / name).exists() or sha256_file(root / name) != expected:
            raise NotReady(f"{name} does not match its frozen hash")
    if gate_hashes() != frozen["gates"]:
        raise NotReady("a gate changed after the settings were frozen")
    tracked = subprocess.run(
        ["git", "ls-files", "--error-unmatch", "configs/frozen.json"], cwd=root, capture_output=True
    )
    if tracked.returncode != 0:
        raise NotReady("configs/frozen.json is not committed")
    if git_state()["git_dirty"]:
        raise NotReady("src/ or configs/ has uncommitted changes, so results could not be traced to a commit")
    return Permit()


def run_final(rerun_reason: str | None = None) -> None:
    permit = preflight()
    record_path = stage_dir("results", False, "final") / "run.json"
    frozen_sha = sha256_file(frozen_path())
    record = read_json(record_path) if record_path.exists() else None
    if record and record.get("finished_at") and not rerun_reason:
        raise NotReady("the final test has already been run; use --rerun-reason only to fix a bug")
    commit = git_state()["git_commit"]
    if (
        record
        and not rerun_reason
        and (record["frozen_sha256"], record["git_commit"]) != (frozen_sha, commit)
    ):
        raise NotReady("the unfinished final run used other settings or code; give --rerun-reason")
    if record is None or rerun_reason:
        earlier = [] if record is None else [*record.pop("earlier_runs", []), record]
        record = {
            "started_at": now_iso(),
            "git_commit": commit,
            "frozen_sha256": frozen_sha,
            "rerun_reason": rerun_reason,
            "steps_done": [],
            "finished_at": None,
            "earlier_runs": earlier,
        }
        write_json(record_path, record)
    context = open_context("final", permit=permit)
    context.run_started = record["started_at"]
    for name, step in STEPS.items():
        if name in record["steps_done"]:
            print(f"{name}: already done", flush=True)
            continue
        print(f"{now_iso()} {name}: running", flush=True)
        for path in step(context):
            print(f"  {path}", flush=True)
        record["steps_done"].append(name)
        write_json(record_path, record)
    record["finished_at"] = now_iso()
    write_json(record_path, record)
    print("final test complete; now run smritikavach.evaluation.summarize")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--rerun-reason")
    args = parser.parse_args()
    try:
        if args.check:
            preflight()
            print("ready for the final test")
        else:
            run_final(args.rerun_reason)
    except (NotReady, FileNotFoundError, efficiency.OnBatteryError) as error:
        sys.exit(f"refused: {error}")


if __name__ == "__main__":
    main()
