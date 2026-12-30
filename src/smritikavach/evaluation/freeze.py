"""Freeze every setting before the final test: python -m smritikavach.evaluation.freeze

Janani runs this once, after training and tuning, and commits configs/frozen.json. It records the
hashes of the settings, the data-hash list and all gates. It does not open heldout files.
"""

from __future__ import annotations

import argparse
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
    sha256_json,
    write_json,
)
from ..models.gate import gate_folder
from .context import WEIGHT_FILES
from .data import required_data

SETTINGS = ("configs/base.yaml", "configs/engine.json", "data/frozen_hashes.json")
VALIDATION = ("results/validation/selection.json", "results/validation/engine_tuning.json")

ENGINE_KEYS = (
    "w_similarity", "w_keep", "w_recency", "w_trust", "tau_days", "keep_threshold", "poison_threshold",
)  # fmt: skip


class NotReadyError(RuntimeError):
    """Something the final test depends on is missing or does not fit."""


def frozen_path() -> Path:
    return project_root() / "configs/frozen.json"


def gate_hashes() -> dict[str, dict[str, str]]:
    out = {}
    for name in GATE_NAMES:
        for seed in load_settings()["train"]["seeds"]:
            folder = gate_folder(name, seed, smoke=False)
            if not (folder / "gate.json").exists():
                raise NotReadyError(f"gate missing: {folder}")
            files = sorted(p for p in folder.iterdir() if p.name in WEIGHT_FILES)
            out[f"{name}/seed{seed}"] = {p.name: sha256_file(p) for p in files}
    return out


def check_ready() -> dict:
    """Refuse unless everything the final test depends on exists and fits together."""
    root = project_root()
    if frozen_path().exists():
        raise NotReadyError(f"{frozen_path()} already exists; frozen settings must not change")
    missing = [name for name in (*SETTINGS, *VALIDATION) if not (root / name).exists()]
    if missing:
        raise NotReadyError(f"missing: {', '.join(missing)}")
    listed = read_json(root / "data/frozen_hashes.json")
    unlisted = [name for name in required_data() if name not in listed]
    if unlisted:
        raise NotReadyError(f"data/frozen_hashes.json has no hash for: {', '.join(unlisted)}")
    engine, tuned = read_json(root / SETTINGS[1]), read_json(root / VALIDATION[1])
    wrong = [key for key in ENGINE_KEYS if key not in engine or engine[key] != tuned["engine"][key]]
    if wrong:
        raise NotReadyError(f"configs/engine.json differs from the validation tuning in: {', '.join(wrong)}")
    gates = gate_hashes()
    tuned_with = f"{tuned['gate']['name']}/seed{tuned['gate']['seed']}"
    if sha256_json(gates[tuned_with]) != tuned["gate"]["sha256"]:
        raise NotReadyError(f"{tuned_with} changed after retrieval was tuned with it; run the tuning again")
    return gates


def freeze() -> dict:
    gates = check_ready()
    root = project_root()
    content = {
        "frozen_at": now_iso(),
        **git_state(),
        "files": {name: sha256_file(root / name) for name in (*SETTINGS, *VALIDATION)},
        "gates": gates,
    }
    write_json(frozen_path(), content)
    return content


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--check", action="store_true", help="only say whether everything is ready")
    args = parser.parse_args(arguments)
    try:
        if args.check:
            check_ready()
            print("ready to freeze")
            return
        freeze()
    except NotReadyError as error:
        sys.exit(f"not frozen: {error}")
    print(f"wrote {frozen_path()}; commit it before the final run")


if __name__ == "__main__":
    main()
