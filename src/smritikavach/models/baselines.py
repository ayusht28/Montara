"""Build the rules and TF-IDF gates: python -m smritikavach.models.baselines [--smoke]"""

from __future__ import annotations

import argparse
import os

import joblib

from .common import load_settings, now_iso, sha256_file, stage_dir, write_json
from .dataset import load_train_val
from .gate import RulesGate, TfidfGate, gate_folder
from .tfidf import fit_tfidf


def build(smoke: bool, data_override=None) -> dict:
    train, val, hashes = load_train_val(smoke, data_override)
    seeds = [0] if smoke else load_settings()["train"]["seeds"]
    models, selection = fit_tfidf(train, val)
    for seed in seeds:  # both baselines are deterministic, so every seed holds the same model
        folder = gate_folder("rules", seed, smoke)
        rules = RulesGate("rules", seed, folder, None).fit(val, hashes)
        folder = gate_folder("tfidf", seed, smoke)
        folder.mkdir(parents=True, exist_ok=True)
        joblib.dump(models, folder / "tfidf.joblib", compress=3)
        gate = TfidfGate("tfidf", seed, folder, None, models=models)
        config = gate.fit(val, hashes)
        config["weights_sha256"] = sha256_file(folder / "tfidf.joblib")
        write_json(folder / "gate.json", config)
    report = {
        "kind": "smoke" if smoke else "validation",
        "created_at": now_iso(),
        "deterministic": True,
        "tfidf_selection": selection,
        "thresholds": {
            n: {k: c[k] for k in ("keep_threshold", "poison_threshold")}
            for n, c in (("rules", rules), ("tfidf", config))
        },
        "data_hashes": hashes,
    }
    write_json(stage_dir("results", smoke, "validation") / "training/baselines.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--data-dir")
    args = parser.parse_args()
    if args.smoke:
        os.environ["SMRITI_SMOKE"] = "1"
    print(build(args.smoke, args.data_dir))


if __name__ == "__main__":
    main()
