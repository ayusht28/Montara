"""Run the whole training plan, one job at a time:

    nohup .venv/bin/python -m smritikavach.models.run_all > logs/run_all.out 2>&1 &

Finished jobs are skipped and an interrupted job continues from its checkpoint, so the same command
also resumes. `--plan` prints the jobs and their state without running anything. Stop with
`kill -TERM <pid>`: the current job saves a checkpoint first.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .common import (
    TRAINED_MODELS,
    load_settings,
    now_iso,
    power_source,
    project_root,
    read_json,
    sha256_file,
    stage_dir,
)
from .dataset import data_dir
from .gate import gate_folder

STOPPED = 3


@dataclass
class Job:
    name: str
    command: list[str]
    done: Callable[[], bool]


def _flags(cell: dict) -> list[str]:
    return [part for key, value in cell.items() for part in (f"--{key.replace('_', '-')}", f"{value:g}")]


class Checks:
    """Decides whether a job's output exists and still belongs to the current data and teacher."""

    def __init__(self, smoke: bool, hashes: dict):
        self.smoke, self.hashes = smoke, hashes

    def teacher_sha(self, seed: int) -> str | None:
        path = gate_folder("teacher", seed, self.smoke) / "model.safetensors"
        return sha256_file(path) if path.exists() else None

    def run(self, model: str, cell: dict) -> bool:
        from .train import make_config, report_path

        path = report_path(make_config(model, 0, smoke=self.smoke, **cell))
        if not path.exists():
            return False
        config = read_json(path)["config"]
        fresh = config["data_hashes"] == self.hashes
        if model == "student_distilled":
            fresh = fresh and config["teacher_sha256"] == self.teacher_sha(0)
        return fresh

    def selection(self, model: str, stage: str) -> bool:
        from .grid import cells, trial_rows, winner
        from .train import selection_path

        if not selection_path(self.smoke).exists():
            return False
        chosen = read_json(selection_path(self.smoke))
        saved = chosen.get("trials", {}).get(model, {})
        if stage not in saved or not all(self.run(model, cell) for cell in cells(model, stage, self.smoke)):
            return False
        # False if a trial was repeated, or the learning rate changed, after the choice was made.
        return (
            saved[stage] == json.loads(json.dumps(trial_rows(model, stage, self.smoke)))
            and chosen[model]["lr"] == winner(saved["lr"])["lr"]
            and (stage != list(saved)[-1] or chosen[model] == winner(saved[stage]))
        )

    def gate(self, model: str, seed: int) -> bool:
        from .train import make_config

        path = gate_folder(model, seed, self.smoke) / "gate.json"
        if not path.exists():
            return False
        gate = read_json(path)
        if gate.get("data_hashes") != self.hashes:
            return False
        if (
            model in TRAINED_MODELS
            and gate.get("run_id") != make_config(model, seed, smoke=self.smoke).run_id
        ):
            return False
        if model == "student_distilled":
            return gate["run_config"]["teacher_sha256"] == self.teacher_sha(seed)
        if model == "student_distilled_int8":
            source = gate_folder("student_distilled", seed, self.smoke) / "model.safetensors"
            return source.exists() and gate.get("source_sha256") == sha256_file(source)
        return True


def plan(smoke: bool, data_override=None) -> list[Job]:
    from .grid import cells, stages

    folder = data_dir(smoke, data_override)
    check = Checks(smoke, {f"{s}.jsonl": sha256_file(folder / f"{s}.jsonl") for s in ("train", "val")})
    common = ["--smoke"] if smoke else []
    data = common + (["--data-dir", str(data_override)] if data_override else [])
    seeds = [0] if smoke else load_settings()["train"]["seeds"]
    module = "smritikavach.models"
    sanity = stage_dir("results", smoke, "validation") / "training"

    jobs = [
        Job(
            "baselines",
            [f"{module}.baselines", *data],
            lambda: all(check.gate(m, s) for m in ("rules", "tfidf") for s in seeds),
        )
    ]
    for model in ("teacher", "student_labels"):
        command = [f"{module}.sanity", "--model", model, *data]
        jobs.append(Job(f"sanity_{model}", command, (sanity / f"sanity_{model}.json").exists))
    for model in TRAINED_MODELS:
        train = [f"{module}.train", "--model", model, *data]
        for stage in stages(model):
            for cell in cells(model, stage, smoke):
                label = "_".join(f"{k}{v:g}" for k, v in cell.items())
                command = [*train, "--seed", "0", *_flags(cell), "--no-promote"]
                done = lambda m=model, c=cell: check.run(m, c)  # noqa: E731
                jobs.append(Job(f"{stage}_{model}_{label}", command, done))
            command = [f"{module}.grid", "--model", model, "--stage", stage, *common]
            done = lambda m=model, s=stage: check.selection(m, s)  # noqa: E731
            jobs.append(Job(f"select_{stage}_{model}", command, done))
        for seed in seeds:
            command = [*train, "--seed", str(seed)]
            jobs.append(Job(f"final_{model}_seed{seed}", command, lambda m=model, s=seed: check.gate(m, s)))
    for seed in seeds:
        command = [f"{module}.export", "--seed", str(seed), *data]
        jobs.append(
            Job(f"export_seed{seed}", command, lambda s=seed: check.gate("student_distilled_int8", s))
        )
    return jobs


def run(jobs: list[Job], log_file: Path) -> int:
    current: dict = {"process": None, "stop": False}

    def forward(*_):
        current["stop"] = True
        if current["process"] is not None:
            current["process"].send_signal(signal.SIGTERM)

    signal.signal(signal.SIGTERM, forward)
    signal.signal(signal.SIGINT, forward)

    def say(text: str) -> None:
        line = f"{now_iso()} {text}"
        print(line, flush=True)
        with open(log_file, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    say(f"start: {len(jobs)} jobs, power {power_source()}")
    # caffeinate keeps the Mac awake; closing the lid on battery still puts it to sleep.
    awake = ["caffeinate", "-i"] if shutil.which("caffeinate") else []
    for number, job in enumerate(jobs, 1):
        label = f"[{number}/{len(jobs)}] {job.name}"
        if job.done():
            say(f"{label}: already done")
            continue
        code = 1
        for attempt in (1, 2):
            if current["stop"]:
                code = STOPPED
                break
            say(f"{label}: running (attempt {attempt})")
            started = time.monotonic()
            with open(log_file, "a", encoding="utf-8") as handle:
                process = subprocess.Popen(
                    [sys.executable, "-m", *job.command],
                    stdout=handle,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
                current["process"] = process
                keeper = subprocess.Popen([*awake, "-w", str(process.pid)]) if awake else None
                code = process.wait()
                current["process"] = None
                if keeper:
                    keeper.wait()
            say(f"{label}: exit {code} after {(time.monotonic() - started) / 60:.1f} min")
            if code in (0, STOPPED):
                break
        if current["stop"] or code == STOPPED:
            say("stopped; run the same command to continue")
            return STOPPED
        if code != 0 or not job.done():
            say(f"FAILED: {job.name}; see {log_file}")
            return 1
    say("all training jobs are complete")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--data-dir", help="smoke only")
    parser.add_argument("--plan", action="store_true", help="print the jobs and exit")
    args = parser.parse_args()
    if args.smoke:
        os.environ["SMRITI_SMOKE"] = "1"
    jobs = plan(args.smoke, args.data_dir)
    if args.plan:
        for job in jobs:
            print("done   " if job.done() else "pending", job.name, "|", " ".join(job.command))
        return
    logs = project_root() / "logs"
    logs.mkdir(exist_ok=True)
    with open(logs / "training.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit("another training plan is already running")
        sys.exit(run(jobs, logs / ("smoke_run_all.log" if args.smoke else "run_all.log")))


if __name__ == "__main__":
    main()
