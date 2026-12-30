"""The tuning plan (validation data and seed 0 only).

Stage "lr": every learning rate, with the settings in train.lr_stage held fixed.
Stage "settings": six trials for each student at its chosen learning rate:
    student_distilled  T x alpha
    student_labels     label smoothing x dropout
The trial that repeats the learning-rate winner reuses that run, so both students get exactly the same
number of runs. They also share rows, batches, epochs, initialisation and selection metric.
The teacher is tuned on its learning rate only.
"""

from __future__ import annotations

import argparse
import itertools

from .common import (
    TRAINED_MODELS,
    family_settings,
    load_settings,
    now_iso,
    project_root,
    read_json,
    write_json,
)
from .train import make_config, report_path, selection_path


def stages(model: str) -> tuple[str, ...]:
    return ("lr",) if model == "teacher" else ("lr", "settings")


def cells(model: str, stage: str, smoke: bool) -> list[dict]:
    """Trial settings. Cells of the "settings" stage have no lr: make_config fills in the chosen one."""
    common = load_settings()["train"]
    if stage == "lr":
        fixed = common["lr_stage"].get(model, {})
        return [{"lr": float(lr), **fixed} for lr in family_settings(model, smoke)["lr_grid"]]
    grid = common["grid" if model == "student_distilled" else "control_grid"]
    trials = [dict(zip(grid, values, strict=True)) for values in itertools.product(*grid.values())]
    return [trials[0], trials[-1]] if smoke else trials


def trial_rows(model: str, stage: str, smoke: bool) -> list[dict]:
    rows = []
    for cell in cells(model, stage, smoke):
        config = make_config(model, 0, smoke=smoke, **cell)
        path = report_path(config)
        if not path.exists():
            raise FileNotFoundError(f"trial missing: {path}")
        best = read_json(path)["best"]
        metrics = {k: best[k] for k in ("selection", "keep_pr_auc", "poison_pr_auc", "step")}
        rows.append({"lr": config.lr, **cell, **metrics, "run_id": config.run_id})
    return rows


def winner(rows: list[dict]) -> dict:
    """Best mean validation PR-AUC; ties go to the earlier trial."""
    best = max(rows, key=lambda r: r["selection"])
    return {k: best[k] for k in ("lr", "T", "alpha", "label_smoothing", "dropout") if k in best}


def select(model: str, stage: str, smoke: bool) -> dict:
    if not smoke and (project_root() / "configs/frozen.json").exists():
        raise PermissionError("settings are frozen")
    rows, path = trial_rows(model, stage, smoke), selection_path(smoke)
    chosen = read_json(path) if path.exists() else {"kind": "smoke" if smoke else "validation"}
    trials = chosen.setdefault("trials", {})
    if stage == "lr":
        trials[model] = {}  # a new learning rate makes older "settings" trials invalid
    trials[model][stage] = rows
    chosen[model] = winner(rows)
    chosen["criterion"] = "mean of keep and poison PR-AUC on validation, seed 0"
    chosen["updated_at"] = now_iso()
    write_json(path, chosen)
    return chosen[model]


def main() -> None:
    parser = argparse.ArgumentParser(description="Choose settings from finished trials")
    parser.add_argument("--model", required=True, choices=TRAINED_MODELS)
    parser.add_argument("--stage", required=True, choices=["lr", "settings"])
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    print(args.model, args.stage, select(args.model, args.stage, args.smoke))


if __name__ == "__main__":
    main()
