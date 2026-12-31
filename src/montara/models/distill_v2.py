# ruff: noqa: E501
"""Version 2 of the "worth remembering" decision. Version 1 and its files are never changed.

    python -m montara.models.distill_v2 extra | search | freeze | test

`search` tries the steps in the order fixed in DECISIONS.md, one at a time, on validation data:
  a. the 1 or 2 messages before as context          c. extra unlabelled messages, scored by the teachers
  b. the average of 3 teachers with other seeds      d. a small grid for temperature and alpha
A step is kept only if the mean validation PR-AUC of Kabir over 3 seeds rises by at least 0.005 and at least 2
of 3 seeds rise. Every trial is saved, also the ones that are dropped. Finished models are not trained again.
Then Kabir-Base is trained with the same context, labelled rows, seeds and number of steps.

`test` runs once, on LongMemEval, which was never used before for this decision. The old LoCoMo test is
computed too, but stands apart and decides nothing.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import shutil
import sys
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch
from sklearn.metrics import average_precision_score

from . import distill
from .calibration import apply_platt, fit_platt, keep_threshold
from .common import (
    git_state,
    load_settings,
    now_iso,
    power_source,
    project_root,
    read_json,
    read_jsonl,
    set_seed,
    sha256_file,
    sha256_json,
    write_json,
)
from .encoder import load_model, load_pretrained
from .losses import bernoulli_kl

log = logging.getLogger("distill_v2")
SEEDS = (0, 1, 2)
MIN_GAIN, MIN_SEEDS = 0.005, 2
CONTEXT_WORDS = 40  # at most this many words of the messages before, the latest ones
GRID = [(t, a) for t in (1.0, 2.0, 4.0) for a in (0.5, 0.9)]
SODA = {
    "repo": "allenai/soda",
    "revision": "fdc848ab0183208ea7808206c91c724414d0a071",
    "file": "valid.parquet",
    "licence": "CC BY 4.0",
    "dialogues": 1500,
}


def folder() -> Path:
    return project_root() / "checkpoints/distill_v2"


def report_path(name: str) -> Path:
    return project_root() / "results/validation/distill_v2" / f"{name}.json"


def test_path() -> Path:
    return project_root() / "results/final/distill_v2.json"


def extra_path() -> Path:
    return project_root() / "data/processed/keep_extra.jsonl"


# ---- data -----------------------------------------------------------------------------------------
def with_context(before: list[str], text: str) -> str:
    """The message, and before it the end of the earlier messages. Both tokenizers know [SEP]."""
    words = " ".join(before).split()[-CONTEXT_WORDS:]
    return f"{' '.join(words)} [SEP] {text}" if words else text


class Rows:
    """The rows of version 1, in the same order, with the `context` messages before each one."""

    def __init__(self, split: str, context: int):
        plain = distill.Rows(split)
        self.ids, self.labels = plain.ids, plain.labels
        self.texts = plain.texts if context == 0 else self._add(split, plain, context)
        self.key = sha256_json([self.ids, self.texts])

    @staticmethod
    def _add(split: str, plain, context: int) -> list[str]:
        from montara.data.sources import load_locomo

        before = {}
        for conversation in load_locomo(load_settings()["data"]["data_seed"], only={split}):
            for session in conversation.sessions:
                texts = [m.text for m in session.messages]
                for i, m in enumerate(session.messages):
                    before[m.id] = texts[max(0, i - context) : i]  # never a later message
        return [with_context(before[i], t) for i, t in zip(plain.ids, plain.texts, strict=True)]

    def __len__(self) -> int:
        return len(self.ids)


def build_extra() -> dict:
    """Unlabelled chat messages with an open licence, without any text that is in val or test."""
    import pyarrow.parquet as parquet

    raw = project_root() / "data/raw/soda" / SODA["file"]
    if not raw.exists():
        raw.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://huggingface.co/datasets/{SODA['repo']}/resolve/{SODA['revision']}/{SODA['file']}"
        with urllib.request.urlopen(url, timeout=60) as reply, raw.open("wb") as out:
            shutil.copyfileobj(reply, out)
    table = parquet.read_table(raw, columns=["dialogue"]).column("dialogue").to_pylist()

    def plain(text: str) -> str:
        return " ".join(re.findall(r"\w+", text.lower()))

    seen = {plain(t) for split in distill.SPLITS for t in distill.Rows(split).texts}
    pick = np.random.default_rng(0).permutation(len(table))[: SODA["dialogues"]]
    rows, dropped = [], 0
    for d in sorted(int(i) for i in pick):
        texts = [str(t).strip() for t in table[d]]
        for i, text in enumerate(texts):
            if not plain(text) or plain(text) in seen:
                dropped += 1
                continue
            seen.add(plain(text))
            rows.append({"id": f"soda-{d}:{i}", "before": texts[max(0, i - 2) : i], "text": text})
    extra_path().write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    report = {**SODA, "raw_sha256": sha256_file(raw), "sha256": sha256_file(extra_path())}
    report |= {"messages": len(rows), "dropped_repeated_or_in_our_data": dropped, "created_at": now_iso()}
    write_json(report_path("extra"), report)
    return report


def extra_texts(context: int) -> list[str]:
    rows = read_jsonl(extra_path())
    return [with_context(r["before"][-context:] if context else [], r["text"]) for r in rows]


# ---- one model ------------------------------------------------------------------------------------
def train(name: str, seed: int, train_rows, val, *, soft=None, mix=None, epochs=None, about=None) -> dict:
    """Like `distill.train_model`, into the folder `name`. Returns the saved report."""
    code, settings, device = git_state(), load_settings()["distill"], distill.best_device()
    kind = "teacher" if name.startswith("teacher") else "student"
    block = settings[kind]
    plan = {
        "name": name,
        "seed": seed,
        "lr": block["lr"],
        "batch": block["batch"],
        "epochs": epochs or block["epochs"],
        "rows": train_rows.key,
        "val": val.key,
        "soft": None if soft is None else sha256_json(np.round(soft, 4).tolist()),
        **(mix or {}),
        **(about or {}),
    }
    target, report_file = folder() / name / f"seed{seed}", report_path(f"trials/{name}_seed{seed}")
    fingerprint = sha256_json(plan)
    if report_file.exists() and (target / "gate.json").exists():
        old = read_json(report_file)
        if old["fingerprint"] == fingerprint:
            return old
    work = target.with_name(target.name + ".work")
    shutil.rmtree(work, ignore_errors=True)
    set_seed(seed)
    model, tokenizer = load_pretrained(kind, settings["dropout"], outputs=1)
    log.info("%s seed %d: %d rows, power %s", name, seed, len(train_rows), power_source())
    if np.isnan(train_rows.labels).any():
        mix = {**mix, "loss_of": partly_labelled_loss, "positive_weight": positive_weight(train_rows.labels)}
    result = distill.fit(
        model, tokenizer, train_rows, val, work, lr=block["lr"], epochs=plan["epochs"], batch=block["batch"],
        seed=seed, device=device, soft=soft, **(mix or {}),
    )  # fmt: skip
    best, tokenizer = load_model(work, kind)
    logits = distill.keep_logits(best.to(device), tokenizer, val.texts, device)
    calibration = fit_platt(logits, val.labels)
    scores = apply_platt(logits, calibration)
    limit = keep_threshold(scores, val.labels)
    weights = sha256_file(work / "model.safetensors")
    write_json(
        work / "gate.json",
        {"name": name, "seed": seed, "keep_threshold": limit, "calibration": calibration,
         "context": plan.get("context", 0), "weights_sha256": weights, "fitted_on": "val"},
    )  # fmt: skip
    shutil.rmtree(target, ignore_errors=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    work.replace(target)
    report = {"kind": "validation", "plan": plan, "fingerprint": fingerprint, **code, "created_at": now_iso()}
    report |= {"power": power_source(), **result, "weights_sha256": weights}
    report["val"] = distill.quality(val.labels, scores, limit)
    write_json(report_file, report)
    log.info("%s seed %d finished: %s", name, seed, json.dumps(report["val"]))
    return report


def positive_weight(labels: np.ndarray) -> float:
    """The weight of version 1: from the labelled rows only."""
    positives = float(np.nansum(labels))
    return (float((~np.isnan(labels)).sum()) - positives) / positives


def partly_labelled_loss(student, labels, pos_weight, teacher=None, temperature=1.0, alpha=0.0):
    """The loss of version 1, where a row without a label (NaN) has only the soft part."""
    known = ~torch.isnan(labels)
    soft = (bernoulli_kl(teacher, student, temperature) * temperature**2).mean()
    if not known.any():
        return alpha * soft, soft, soft.detach() * 0
    hard = torch.nn.functional.binary_cross_entropy_with_logits(
        student[known], labels[known], pos_weight=pos_weight
    )
    # Scaled by the share of labelled rows, so that every labelled row counts as much as in version 1.
    return alpha * soft + (1 - alpha) * hard * known.float().mean(), soft, hard


# ---- teachers and soft scores ---------------------------------------------------------------------
def logits_of(name: str, seed: int, texts: list[str]) -> np.ndarray:
    device = distill.best_device()
    model, tokenizer = load_model(folder() / name / f"seed{seed}", "teacher")
    return distill.keep_logits(model.to(device), tokenizer, texts, device)


def teacher(context: int, seed: int) -> dict:
    name = f"teacher_c{context}"
    return train(name, seed, Rows("train", context), Rows("val", context), about={"context": context})


def soft_scores(context: int, seeds: tuple[int, ...], extra: bool) -> np.ndarray:
    """The mean probability of the teachers, as a logit. Saved, because a teacher is slow."""
    parts = []
    for seed in seeds:
        name = f"teacher_c{context}"
        for part, texts in (
            ("train", Rows("train", context).texts),
            *([("extra", extra_texts(context))] if extra else []),
        ):
            weights = sha256_file(folder() / name / f"seed{seed}/model.safetensors")
            key, path = sha256_json([weights, texts]), folder() / name / f"seed{seed}/{part}_logits.npz"
            if not path.exists() or str(np.load(path)["key"]) != key:
                np.savez(path, logits=logits_of(name, seed, texts), key=key)
            parts.append((seed, np.load(path)["logits"]))
    each = [np.concatenate([p for s, p in parts if s == seed]) for seed in seeds]
    if len(each) == 1:
        return each[0]
    mean = np.clip(np.mean([1 / (1 + np.exp(-x)) for x in each], axis=0), 1e-6, 1 - 1e-6)
    return np.log(mean / (1 - mean))


def training_rows(context: int, extra: bool):
    rows = Rows("train", context)
    if not extra:
        return rows
    more = extra_texts(context)
    texts = [*rows.texts, *more]
    labels = np.concatenate([rows.labels, np.full(len(more), np.nan, np.float32)])
    return Joined(texts, labels, sha256_json([rows.key, more]))


class Joined:
    def __init__(self, texts: list[str], labels: np.ndarray, key: str):
        self.texts, self.labels, self.key = texts, labels, key

    def __len__(self) -> int:
        return len(self.texts)


# ---- the search -----------------------------------------------------------------------------------
def kabir(plan: dict) -> list[float]:
    """Validation PR-AUC of the 3 seeds of Kabir with this plan."""
    rows, val = training_rows(plan["context"], plan["extra"]), Rows("val", plan["context"])
    soft = soft_scores(plan["context"], tuple(plan["teachers"]), plan["extra"])
    mix = {"temperature": plan["temperature"], "alpha": plan["alpha"]}
    return [
        train(name_of(plan), s, rows, val, soft=soft, mix=mix, about={"context": plan["context"]})["val"][
            "pr_auc"
        ]
        for s in SEEDS
    ]


def name_of(plan: dict) -> str:
    more = "_extra" if plan["extra"] else ""
    return (
        f"kabir_c{plan['context']}_t{len(plan['teachers'])}{more}_T{plan['temperature']:g}_a{plan['alpha']:g}"
    )


def better(new: list[float], old: list[float]) -> bool:
    return (
        np.mean(new) - np.mean(old) >= MIN_GAIN
        and sum(n > o for n, o in zip(new, old, strict=True)) >= MIN_SEEDS
    )


def search() -> dict:
    if test_path().exists():
        raise PermissionError("the final test has already run")
    settings = load_settings()["distill"]
    plan = {"context": 0, "teachers": [0], "extra": False}
    plan |= {"temperature": settings["temperature"], "alpha": settings["alpha"]}
    best = [read_json(distill.report_path(f"kabir_seed{s}"))["val"]["pr_auc"] for s in SEEDS]
    steps = [{"step": "version 1", "plan": dict(plan), "val_pr_auc": best}]

    def attempt(step: str, options: list[dict]) -> None:
        nonlocal plan, best
        tried = []
        for change in options:
            new = {**plan, **change}
            tried.append((new, kabir(new)))
        chosen, scores = max(tried, key=lambda t: np.mean(t[1]))
        kept = better(scores, best)
        for new, values in tried:
            steps.append(
                {"step": step, "plan": new, "val_pr_auc": values, "mean": float(np.mean(values)),
                 "gain": float(np.mean(values) - np.mean(best)), "kept": kept and new is chosen}
            )  # fmt: skip
            log.info("%s", json.dumps(steps[-1]))
        if kept:
            plan, best = chosen, scores
        write_json(
            report_path("search"), {"kind": "validation", "finished": False, "steps": steps, "plan": plan}
        )

    for context in (1, 2):
        teacher(context, 0)
    attempt("a. context", [{"context": 1}, {"context": 2}])
    if plan["context"] == 0:
        teacher(0, 0)
    for seed in SEEDS[1:]:
        teacher(plan["context"], seed)
    attempt("b. three teachers", [{"teachers": list(SEEDS)}])
    attempt("c. extra unlabelled messages", [{"extra": True}])
    grid = [{"temperature": t, "alpha": a} for t, a in GRID if (t, a) != (plan["temperature"], plan["alpha"])]
    attempt("d. temperature and alpha", grid)

    # The control: the same context, labelled rows, seeds and number of steps, but no teacher.
    rows, val = Rows("train", plan["context"]), Rows("val", plan["context"])
    batch, epochs = settings["student"]["batch"], settings["student"]["epochs"]
    total = -(-len(training_rows(plan["context"], plan["extra"])) // batch) * epochs
    same = round(total / -(-len(rows) // batch))
    base = [train("kabir_base", s, rows, val, epochs=same, about={"context": plan["context"]}) for s in SEEDS]
    report = {
        "kind": "validation",
        "finished": True,
        "created_at": now_iso(),
        "rule": {"min_gain": MIN_GAIN, "min_seeds": MIN_SEEDS},
        "steps": steps,
        "plan": plan,
        "changed": plan["context"] != 0
        or len(plan["teachers"]) > 1
        or plan["extra"]
        or len({s["kept"] for s in steps[1:]}) > 1,
        "kabir": best,
        "kabir_name": name_of(plan),
        "kabir_base": [r["val"]["pr_auc"] for r in base],
        "steps_of_kabir": total,
        "steps_of_kabir_base": base[0]["steps"],
        "teachers": {
            f"seed{s}": read_json(report_path(f"trials/teacher_c{plan['context']}_seed{s}"))["val"]
            for s in SEEDS
        },
    }
    write_json(report_path("search"), report)
    return report


# ---- freeze and the final check -------------------------------------------------------------------
def outside(context: int) -> SimpleNamespace:
    """What the user says in the evidence sessions of LongMemEval; `has_answer` is the dataset's own mark."""
    raw = project_root() / "data/raw/longmemeval/longmemeval_s_cleaned.json"
    if sha256_file(raw) != load_settings()["data"]["longmemeval_sha256"]:
        raise RuntimeError("the LongMemEval file changed")
    ids, texts, labels, seen = [], [], [], set()
    for q in json.loads(raw.read_text(encoding="utf-8")):
        for sid, turns in zip(q["haystack_session_ids"], q["haystack_sessions"], strict=True):
            if sid not in q["answer_session_ids"] or sid in seen:
                continue
            seen.add(sid)
            for i, turn in enumerate(turns):
                if turn["role"] == "user" and turn["content"].strip():
                    before = [t["content"] for t in turns[max(0, i - context) : i]]
                    ids.append(f"{sid}:{i}")
                    texts.append(with_context(before, turn["content"]) if context else turn["content"])
                    labels.append(float(bool(turn.get("has_answer"))))
    return SimpleNamespace(
        ids=ids, texts=texts, labels=np.array(labels, np.float32), key=sha256_json([ids, texts])
    )


def members(plan: dict) -> dict[str, tuple[Path, str, int]]:
    """Every model of the final check: its folder, its kind and its context."""
    old, new = project_root() / "checkpoints/distill", folder()
    out = {"v1 teacher/seed0": (old / "teacher/seed0", "teacher", 0)}
    out |= {f"v1 kabir/seed{s}": (old / f"kabir/seed{s}", "student", 0) for s in SEEDS}
    out |= {f"v1 kabir_base/seed{s}": (old / f"kabir_base/seed{s}", "student", 0) for s in SEEDS}
    context = plan["context"]
    teachers = new / f"teacher_c{context}"
    out |= {f"v2 teacher/seed{s}": (teachers / f"seed{s}", "teacher", context) for s in plan["teachers"]}
    out |= {f"v2 kabir/seed{s}": (new / name_of(plan) / f"seed{s}", "student", context) for s in SEEDS}
    return out | {f"v2 kabir_base/seed{s}": (new / f"kabir_base/seed{s}", "student", context) for s in SEEDS}


def freeze() -> dict:
    if test_path().exists():
        raise PermissionError("the final test has already run")
    found = read_json(report_path("search"))
    if not found["finished"]:
        raise RuntimeError("the search is not finished")
    if not found["changed"]:
        raise RuntimeError("no step helped, so there is no version 2: version 1 stays")
    models = members(found["plan"])
    frozen = {
        "created_at": now_iso(),
        "plan": found["plan"],
        "app_seed": int(np.argmax(found["kabir"])),
        "weights": {k: sha256_file(p / "model.safetensors") for k, (p, _, _) in models.items()},
        "gates": {k: sha256_file(p / "gate.json") for k, (p, _, _) in models.items()},
        "longmemeval": outside(found["plan"]["context"]).key,
        "locomo_test": sha256_file(distill.data_path("test")),
    }
    write_json(report_path("frozen"), frozen)
    return frozen


def final_test() -> dict:
    code = git_state()
    if test_path().exists():
        raise PermissionError(f"the final test has already run: {test_path()}")
    if code["git_dirty"]:
        raise RuntimeError("commit the code first: the test runs only once and must belong to a commit")
    frozen = read_json(report_path("frozen"))
    models, device = members(frozen["plan"]), distill.best_device()
    context = frozen["plan"]["context"]
    if outside(context).key != frozen["longmemeval"]:
        raise RuntimeError("the outside data changed after the freeze")
    if sha256_file(distill.data_path("test")) != frozen["locomo_test"]:
        raise RuntimeError("the old test changed after the freeze")
    sets = {c: {"longmemeval": outside(c), "old_locomo_test": Rows("test", c)} for c in {0, context}}
    results, saved = {}, {name: {} for name in ("longmemeval", "old_locomo_test")}
    for key, (path, kind, uses) in models.items():
        if (
            sha256_file(path / "model.safetensors") != frozen["weights"][key]
            or sha256_file(path / "gate.json") != frozen["gates"][key]
        ):
            raise RuntimeError(f"{key} changed after the freeze")
        gate = read_json(path / "gate.json")
        model, tokenizer = load_model(path, kind)
        entry = {
            "parameters": sum(p.numel() for p in model.parameters()),
            "weight_bytes": (path / "model.safetensors").stat().st_size,
            "context": uses,
        }
        model.to(device)
        for name, data in sets[uses].items():
            scores = apply_platt(
                distill.keep_logits(model, tokenizer, data.texts, device), gate["calibration"]
            )
            saved[name][key] = scores
            entry[name] = distill.quality(data.labels, scores, gate["keep_threshold"])
        if key.endswith(f"seed{frozen['app_seed']}") or "teacher/seed0" in key:
            model.to("cpu")
            timed = SimpleNamespace(keep=lambda t, m=model, k=tokenizer: distill.keep_logits(m, k, t, "cpu"))
            entry["cpu"] = distill.cpu_speed(timed, sets[uses]["old_locomo_test"].texts)
        results[key] = entry
        log.info("%s: %s", key, json.dumps(entry))
    for name, scores in saved.items():
        data = sets[0][name]
        path = project_root() / f"results/final/predictions/distill_v2_{name}.jsonl"
        rows = ({"id": i, "keep_label": int(y), **{k: float(v[n]) for k, v in scores.items()}}
                for n, (i, y) in enumerate(zip(data.ids, data.labels, strict=True)))  # fmt: skip
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    report = {
        "kind": "final", **code, "created_at": now_iso(), "plan": frozen["plan"], "app_seed": frozen["app_seed"],
        "frozen_sha256": sha256_file(report_path("frozen")),
        "messages": {n: len(d.ids) for n, d in sets[0].items()},
        "models": results, **conclusions(saved, {n: d.labels for n, d in sets[0].items()}),
    }  # fmt: skip
    write_json(test_path(), report)
    return report


def conclusions(saved: dict, labels: dict, repeats: int = 1000) -> dict:
    """Means over the seeds, and the gains with a 95% interval over messages."""
    summary, gains = {}, {}
    for name, scores in saved.items():
        y = labels[name]
        groups = {
            g: [v for k, v in scores.items() if k.startswith(g + "/")]
            for g in dict.fromkeys(k.split("/")[0] for k in scores)
        }
        summary[name] = {
            g: {"pr_auc_mean": float(np.mean(a := [average_precision_score(y, s) for s in v])),
                "pr_auc_std": float(np.std(a, ddof=1)) if len(a) > 1 else None}
            for g, v in groups.items()
        }  # fmt: skip
        gains[name] = {}
        for title, one, two in (
            ("v2_minus_v1", "v2 kabir", "v1 kabir"),
            ("v2_minus_its_base", "v2 kabir", "v2 kabir_base"),
        ):
            rng, draws = np.random.default_rng(0), []
            for _ in range(repeats):
                i = rng.integers(0, len(y), len(y))
                means = [
                    np.mean([average_precision_score(y[i], s[i]) for s in groups[g]]) for g in (one, two)
                ]
                draws.append(means[0] - means[1])
            low, high = np.percentile(draws, [2.5, 97.5])
            point = summary[name][one]["pr_auc_mean"] - summary[name][two]["pr_auc_mean"]
            gains[name][title] = {"pr_auc": float(point), "low": float(low), "high": float(high)}
    return {
        "summary": summary,
        "gains": gains,
        "version_2_is_better": bool(gains["longmemeval"]["v2_minus_v1"]["low"] > 0),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("stage", choices=["extra", "search", "freeze", "test"])
    stage = parser.parse_args().stage
    (project_root() / "logs").mkdir(exist_ok=True)
    handlers = [
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(project_root() / "logs/distill_v2.log"),
    ]
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", handlers=handlers)
    for noisy in ("httpx", "httpcore", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    report = {"extra": build_extra, "search": search, "freeze": freeze, "test": final_test}[stage]()
    log.info("%s: %s", stage, json.dumps(report)[:3000])


if __name__ == "__main__":
    main()
