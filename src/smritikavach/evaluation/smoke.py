"""Run every experiment on the smoke data: python -m smritikavach.evaluation.smoke [--skip-answers]

Writes only to results/smoke/. The numbers mean nothing; this only proves that the code runs.
"""

from __future__ import annotations

import argparse
import os
import time

from ..models.common import write_json
from . import tune
from .context import open_context
from .final import STEPS
from .summarize import summarize


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--data-dir")
    parser.add_argument("--skip-answers", action="store_true")
    args = parser.parse_args()
    os.environ["SMRITI_SMOKE"] = "1"
    if args.skip_answers:
        os.environ["SMRITI_SKIP_ANSWERS"] = "1"
    context = open_context("smoke", args.data_dir)
    if not context.gates:
        raise SystemExit("no smoke gates; run smritikavach.models.run_all --smoke first")
    for name, step in {"tune": tune.run, **STEPS}.items():
        started = time.monotonic()
        files = step(context)
        print(f"{name}: {len(files)} files in {time.monotonic() - started:.1f} s", flush=True)
    print(write_json(context.folder / "summary.json", summarize(context.folder, "smoke")))


if __name__ == "__main__":
    main()
