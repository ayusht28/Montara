"""Freeze every setting before the final test: python -m smritikavach.evaluation.freeze

Janani runs this once, after training and tuning, and commits configs/frozen.json. It records the
hashes of the settings, the data-hash list and all gates. It does not open heldout files.
"""

from __future__ import annotations

import sys
from pathlib import Path

from ..models.common import (
    GATE_NAMES,
    git_state,
    load_settings,
    now_iso,
    project_root,
    read_json,
    sha256_file,
    write_json,
)
from ..models.gate import gate_folder
from .context import WEIGHT_FILES

SETTINGS = ("configs/base.yaml", "configs/engine.json", "data/frozen_hashes.json")
VALIDATION = ("results/validation/selection.json", "results/validation/engine_tuning.json")


def frozen_path() -> Path:
    return project_root() / "configs/frozen.json"


def gate_hashes() -> dict[str, dict[str, str]]:
    out = {}
    for name in GATE_NAMES:
        for seed in load_settings()["train"]["seeds"]:
            folder = gate_folder(name, seed, smoke=False)
            if not (folder / "gate.json").exists():
                raise FileNotFoundError(f"gate missing: {folder}")
            files = sorted(p for p in folder.iterdir() if p.name in WEIGHT_FILES)
            out[f"{name}/seed{seed}"] = {p.name: sha256_file(p) for p in files}
    return out


def freeze() -> dict:
    root = project_root()
    if frozen_path().exists():
        raise FileExistsError(f"{frozen_path()} already exists")
    for name in (*SETTINGS, *VALIDATION):
        if not (root / name).exists():
            raise FileNotFoundError(f"{name} is missing")
    engine, tuned = read_json(root / SETTINGS[1]), read_json(root / VALIDATION[1])
    wrong = [key for key, value in tuned["engine"].items() if engine.get(key) != value]
    if wrong:
        raise ValueError(f"configs/engine.json differs from the validation tuning in: {', '.join(wrong)}")
    content = {
        "frozen_at": now_iso(),
        **git_state(),
        "files": {name: sha256_file(root / name) for name in (*SETTINGS, *VALIDATION)},
        "gates": gate_hashes(),
    }
    write_json(frozen_path(), content)
    return content


if __name__ == "__main__":
    try:
        freeze()
    except (FileNotFoundError, FileExistsError, ValueError) as error:
        sys.exit(f"not frozen: {error}")
    print(f"wrote {frozen_path()}; commit it before the final run")
