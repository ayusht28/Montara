"""Steady-state training speed on the real length distribution:
python -m smritikavach.models.timing --model teacher --minutes 10 [--smoke [--data-dir DIR]]

The MacBook Air has no fan, so the estimate uses the slowest of the later minutes, not the first batches.
"""

from __future__ import annotations

import argparse
import os
import time

import numpy as np
import torch

from .common import now_iso, power_source, stage_dir, write_json
from .dataset import load_train_val
from .train import Trainer, make_config


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--model", choices=["teacher", "student_labels"], required=True)
    parser.add_argument("--minutes", type=float, default=10.0)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--data-dir")
    args = parser.parse_args()
    if args.smoke:
        os.environ["SMRITI_SMOKE"] = "1"
    train, val, _ = load_train_val(args.smoke, args.data_dir)
    config = make_config(args.model, 0, smoke=args.smoke)
    config.max_steps = None
    trainer = Trainer(config, train, val, checkpoint_minutes=15)
    trainer.model.train()
    clock, times, ends = time.monotonic(), [], []
    while time.monotonic() - clock < args.minutes * 60:
        started = time.monotonic()
        trainer.step %= trainer.total_steps
        trainer._one_step()
        times.append(time.monotonic() - started)
        ends.append(time.monotonic() - clock)
    minute = np.array(ends) // 60
    per_minute = [float(np.mean(np.array(times)[minute == m])) for m in np.unique(minute)]
    step_seconds = max(per_minute[len(per_minute) // 2 :])
    report = {
        "kind": "smoke" if args.smoke else "validation",
        "created_at": now_iso(),
        "model": args.model,
        "minutes": args.minutes,
        "power": power_source(),
        "effective_batch": config.micro_batch * config.accumulation,
        "steps_timed": len(times),
        "seconds_per_step_by_minute": per_minute,
        "seconds_per_step_used": step_seconds,
        "mps_memory_gb": torch.mps.driver_allocated_memory() / 1e9 if config.device == "mps" else None,
        "train_rows": len(train),
        "token_length_mean": float(trainer.lengths.mean()),
        "steps_per_run": trainer.total_steps,
        "minutes_per_run": step_seconds * trainer.total_steps / 60,
    }
    write_json(stage_dir("results", args.smoke, "validation") / f"training/timing_{args.model}.json", report)
    print(report)


if __name__ == "__main__":
    main()
