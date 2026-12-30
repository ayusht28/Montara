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
from . import conflict_need
from .context import WEIGHT_FILES
from .data import required_data

SETTINGS = ("configs/base.yaml", "configs/engine.json", "data/frozen_hashes.json")
VALIDATION = ("results/validation/selection.json", "results/validation/engine_tuning.json")
CONFLICT_NEED = "results/validation/conflict_need.json"
CONFLICT_CHECK = "results/validation/conflict_check.json"  # required only if the check is needed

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
    missing = [name for name in (*SETTINGS, *VALIDATION, CONFLICT_NEED) if not (root / name).exists()]
    if missing:
        raise NotReadyError(f"missing: {', '.join(missing)}")
    listed = read_json(root / "data/frozen_hashes.json")
    unlisted = [name for name in required_data() if name not in listed]
    if unlisted:
        raise NotReadyError(f"data/frozen_hashes.json has no hash for: {', '.join(unlisted)}")
    if "locomo_per_family" not in load_settings()["answer_sample"]:
        raise NotReadyError("configs/base.yaml has no answer_sample.locomo_per_family")
    engine, tuned = read_json(root / SETTINGS[1]), read_json(root / VALIDATION[1])
    wrong = [key for key in ENGINE_KEYS if key not in engine or engine[key] != tuned["engine"][key]]
    if wrong:
        raise NotReadyError(f"configs/engine.json differs from the validation tuning in: {', '.join(wrong)}")
    gates = gate_hashes()
    tuned_with = f"{tuned['gate']['name']}/seed{tuned['gate']['seed']}"
    if sha256_json(gates[tuned_with]) != tuned["gate"]["sha256"]:
        raise NotReadyError(f"{tuned_with} changed after retrieval was tuned with it; run the tuning again")
    _check_conflict_decision(gates, listed)
    return gates


def _check_conflict_decision(gates: dict, data_hashes: dict) -> None:
    """The decision must belong to the gates, data and limit that are being frozen."""
    need = read_json(project_root() / CONFLICT_NEED)
    again = "run smritikavach.evaluation.conflict_need again"
    if need.get("kind") != "validation":
        raise NotReadyError(f"{CONFLICT_NEED} is labelled {need.get('kind')!r}, not 'validation'")
    current = {
        str(seed): sha256_json(gates[f"{conflict_need.GATE}/seed{seed}"])
        for seed in load_settings()["train"]["seeds"]
    }
    if need["gate"] != {"name": conflict_need.GATE, "sha256": current}:
        raise NotReadyError(f"{CONFLICT_NEED} is older than the gates, or measured others; {again}")
    changed = [n for n, sha in need["data_hashes"].items() if data_hashes.get(n) != sha]
    if changed:
        raise NotReadyError(f"{CONFLICT_NEED} was measured on other data: {', '.join(changed)}; {again}")
    try:
        limit = conflict_need.recall_limit()
    except KeyError as error:
        raise NotReadyError(error.args[0]) from error
    if need["limit"] != limit or need["needed"] is not bool(conflict_need.reasons(need["families"], limit)):
        raise NotReadyError(f"{CONFLICT_NEED} does not follow the rule with the limit {limit}; {again}")
    if not need["needed"]:
        return
    path = project_root() / CONFLICT_CHECK
    if not path.exists():
        raise NotReadyError(f"the conflict check is needed, but {CONFLICT_CHECK} is missing")
    report = read_json(path)
    if report.get("kind") != "validation" or report.get("gate") != need["gate"]:
        raise NotReadyError(f"{CONFLICT_CHECK} is not a validation report about the current gates")


def freeze() -> dict:
    gates = check_ready()
    root = project_root()
    names = [*SETTINGS, *VALIDATION, CONFLICT_NEED]
    if (root / CONFLICT_CHECK).exists():
        names.append(CONFLICT_CHECK)
    content = {
        "frozen_at": now_iso(),
        **git_state(),
        "files": {name: sha256_file(root / name) for name in names},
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
