#!/usr/bin/env python3
"""Final check of the whole project (PROJECT.md section 11).

    python scripts/verify_all.py            run all 11 checks; exit 0 only if every one passes
    python scripts/verify_all.py --only 6 7  run some checks while developing (never counts as final)

Each check prints one line: PASS, GAP or FAIL. GAP is allowed only when the gap is written in GAPS.md
and Kartik agreed in reviews/ with a line such as: AGREED GAP: G4 for check 8
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import socket
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
MAX_BYTES = 20 * 1024 * 1024
DELIVERABLES = (
    "README.md",
    "scripts/run_demo.py",
    "docs/report.docx",
    "docs/paper.tex",
    "docs/slides.pptx",
    "docs/VIVA_GUIDE.md",
    "docs/DEMO_SCRIPT.md",
    "docs/DATA_CARD.md",
    "docs/MODEL_CARD.md",
    "docs/THREAT_MODEL.md",
    "docs/RELATED_WORK.md",
)
LEFTOVER = re.compile(
    r"\b(TODO|FIXME|TBD|XXX+|lorem ipsum|placeholder)\b|Not measured yet|\[NM:|\{\{", re.IGNORECASE
)
# The only fields that may stay open: the user fills these in.
COLLEGE_FIELD = re.compile(r"\[\[(COLLEGE|GUIDE|ROLL NUMBER|STUDENT NAME|DEPARTMENT|DATE)[^\]]*\]\]")
NUMBER = re.compile(r"(?<![\w.])\d+(?:,\d{3})*(?:\.\d+)?\s?%|(?<![\w.])\d+\.\d+(?![\w.]*\d)")


SUMMARY = "results/final/distillation.json"
FROZEN = "results/validation/distill/frozen.json"
RELATION = "results/final/relation.json"
RELATION_FROZEN = "results/validation/relation/frozen.json"
TIMELINES = "results/final/timelines.json"
TIMELINES_TUNED = "results/validation/timelines.json"
# Files written by code that a document may take numbers from.
SOURCES = re.compile(
    r"results/final/\w+\.json|results/validation/(?:distill/|relation/)?\w+\.json|data/reports/\w+\.json"
    r"|configs/engine\.json"
)


class Failed(Exception):
    """A check found a problem."""


def need(condition: object, message: str) -> None:
    if not condition:
        raise Failed(message)


def run(*command: str, cwd: Path = ROOT, timeout: int = 1800, env: dict | None = None) -> str:
    done = subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env or os.environ.copy()
    )
    text = (done.stdout + done.stderr).strip()
    need(done.returncode == 0, f"`{' '.join(command[:5])}` exited {done.returncode}: {text[-600:]}")
    return text


def read_json(name: str) -> dict:
    path = ROOT / name
    need(path.exists(), f"{name} is missing")
    return json.loads(path.read_text(encoding="utf-8"))


def document_text(path: Path) -> str:
    """Plain text of a document, including tables, notes, headers and footers of Office files."""
    if path.suffix not in (".docx", ".pptx"):
        return path.read_text(encoding="utf-8")
    parts = []
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if re.search(r"(document|slide\d+|notesSlide\d+|header\d*|footer\d*|footnotes)\.xml$", name):
                for block in ElementTree.fromstring(archive.read(name)).iter():
                    if block.tag.endswith("}p"):
                        parts.append("".join(t.text or "" for t in block.iter() if t.tag.endswith("}t")))
    return "\n".join(parts)


def documents() -> dict[str, str]:
    out = {}
    for name in DELIVERABLES:
        if not name.endswith(".py"):
            need((ROOT / name).exists(), f"missing deliverable: {name}")
            out[name] = document_text(ROOT / name)
    return out


def dig(node: object, dotted: str) -> object:
    """The value at a path such as models/teacher/seed0/test/f1. A name may itself contain a slash."""
    parts, start = dotted.split("/"), 0
    while start < len(parts):
        key = parts[start]
        if isinstance(node, list) and key.isdigit() and int(key) < len(node):
            node, start = node[int(key)], start + 1
            continue
        for end in range(len(parts), start, -1):  # the longest name first
            name = "/".join(parts[start:end])
            if isinstance(node, dict) and name in node:
                node, start = node[name], end
                break
        else:
            raise Failed(f"the results have no value at {dotted}")
    return node


# 1 -----------------------------------------------------------------------------------------------
def check_tests() -> str:
    run(PY, "-m", "ruff", "check", ".")
    last = run(PY, "-m", "pytest", "-q", "-p", "no:cacheprovider").splitlines()[-1]
    need("passed" in last and "failed" not in last, last)
    need("skipped" not in last and "xfailed" not in last, f"some tests did not run: {last}")
    big = [
        n
        for n in run("git", "ls-files", "-z").split("\0")
        if n and (ROOT / n).exists() and (ROOT / n).stat().st_size > MAX_BYTES
    ]
    need(not big, f"tracked files over 20 MB: {big}")
    return f"{last.strip('= ')}; ruff clean; no tracked file over 20 MB"


# 2 -----------------------------------------------------------------------------------------------
def rows_of(name: str) -> list[dict]:
    path = ROOT / name
    need(path.exists(), f"{name} is missing")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def check_data() -> str:
    """The data is the frozen data, can be rebuilt from the raw file, and the splits do not overlap."""
    frozen = read_json(FROZEN)["data"]
    with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as folder:
        for part in ("configs", "data/raw"):
            target = Path(folder) / part
            target.parent.mkdir(parents=True, exist_ok=True)
            target.symlink_to(ROOT / part)
        env = {**os.environ, "MONTARA_ROOT": folder, "PYTHONPATH": str(ROOT / "src")}
        run(PY, "-m", "montara.models.distill", "data", env=env)
        for split in ("train", "val", "test"):
            name = f"data/processed/keep_{split}.jsonl"
            need(sha256(ROOT / name) == frozen[split], f"{name} is not the frozen file")
            need(sha256(Path(folder) / name) == frozen[split], f"{name} cannot be rebuilt from the raw data")
    splits = {s: rows_of(f"data/processed/keep_{s}.jsonl") for s in ("train", "val", "test")}
    for one, two in (("train", "val"), ("train", "test"), ("val", "test")):
        shared = {r["conversation_id"] for r in splits[one]} & {r["conversation_id"] for r in splits[two]}
        need(not shared, f"{one} and {two} share conversations: {sorted(shared)}")
    seen = {" ".join(r["text"].lower().split()) for r in splits["train"]}
    for split in ("val", "test"):
        same = [r["id"] for r in splits[split] if " ".join(r["text"].lower().split()) in seen]
        need(not same, f"{split} messages also in train: {same[:5]}")
    tracked = run("git", "ls-files", "data").split()
    need(not [n for n in tracked if n.endswith(".jsonl")], "dataset text is tracked by git")
    sizes = ", ".join(f"{len(v)} {k}" for k, v in splits.items())
    return f"frozen data rebuilt from the raw file; {sizes} messages; no shared conversation or text"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# 3 -----------------------------------------------------------------------------------------------
def check_results() -> str:
    """All models are there, belong to the frozen files, and the measures follow from the saved scores."""
    from sklearn.metrics import average_precision_score, f1_score, precision_score, recall_score

    result, frozen = read_json(SUMMARY), read_json(FROZEN)
    need(result.get("kind") == "final", "the result is not labelled final")
    need(result.get("git_dirty") is False, "the final test ran on uncommitted code")
    run("git", "cat-file", "-e", f"{result['git_commit']}^{{commit}}")
    need(result["frozen_sha256"] == sha256(ROOT / FROZEN), "the frozen file changed after the test")
    need(result["seeds"] == frozen["seeds"], "tested and frozen seeds differ")
    wanted = {"teacher/seed0"} | {f"{m}/seed{s}" for m in ("kabir", "kabir_base") for s in frozen["seeds"]}
    need(set(result["models"]) == wanted | {"word_model"}, f"models: {sorted(result['models'])}")
    need(set(frozen["weights"]) == wanted, "a tested model was not frozen")
    rows = rows_of("results/final/predictions/distillation.jsonl")
    labels = {r["id"]: r["keep_label"] for r in rows_of("data/processed/keep_test.jsonl")}
    need({r["id"]: r["keep_label"] for r in rows} == labels, "the scores belong to other test messages")
    truth = [r["keep_label"] for r in rows]
    for key in sorted(wanted):
        entry, scores = result["models"][key], [r[key] for r in rows]
        weights = ROOT / "checkpoints/distill" / key / "model.safetensors"
        need(sha256(weights) == entry["weights_sha256"] == frozen["weights"][key], f"{key}: other weights")
        said = [score >= entry["keep_threshold"] for score in scores]
        again = {
            "precision": precision_score(truth, said, zero_division=0),
            "recall": recall_score(truth, said),
            "f1": f1_score(truth, said),
            "pr_auc": average_precision_score(truth, scores),
        }
        for measure, value in again.items():
            need(abs(value - entry["test"][measure]) < 1e-9, f"{key}: {measure} does not follow from scores")
    done = f"{len(wanted)} models, seeds {frozen['seeds']}; every measure recomputed from {len(rows)} scores"
    return f"{done}; {check_relation_results()}; {check_timeline_results()}"


def check_relation_results() -> str:
    """The same for the relation decision. It may be missing only while the report says so (gap G8)."""
    from sklearn.metrics import f1_score

    if not (ROOT / RELATION).exists():
        need(not (ROOT / RELATION_FROZEN).exists(), "relation models are frozen, but there is no final test")
        need(re.search(r"^\W*G8\b", (ROOT / "GAPS.md").read_text(), re.M), "no relation result and no gap G8")
        return "no relation model (gap G8)"
    result, frozen = read_json(RELATION), read_json(RELATION_FROZEN)
    need(
        result.get("kind") == "final" and result.get("git_dirty") is False, "relation: not a clean final test"
    )
    run("git", "cat-file", "-e", f"{result['git_commit']}^{{commit}}")
    need(result["frozen_sha256"] == sha256(ROOT / RELATION_FROZEN), "relation: the frozen file changed")
    need(
        set(result["models"]) == set(frozen["weights"]) | {"word_model", "rule"},
        "relation: other models tested",
    )
    need(set(result["pairs"]) == {"test", "hidden"}, "relation: the test or the hidden pairs are missing")
    need(result["seeds"] == frozen["seeds"], "relation: tested and frozen seeds differ")
    names = ("NEW", "SAME", "ADDS_DETAIL", "REPLACES")
    count = 0
    for split in result["pairs"]:
        source = (
            "data/heldout/relations.jsonl" if split == "hidden" else f"data/processed/relations_{split}.jsonl"
        )
        need(sha256(ROOT / source) == frozen["data"][split], f"relation: the {split} data changed")
        rows = rows_of(f"results/final/predictions/relation_{split}.jsonl")
        labels = {r["pair_id"]: r["label"] for r in rows_of(source)}
        need({r["pair_id"]: r["label"] for r in rows} == labels, f"relation: scores of other {split} pairs")
        need(len(rows) == len(labels) == result["pairs"][split] > 0, f"relation: number of {split} pairs")
        truth, found = [r["label"] for r in rows], {}
        for key, weights in frozen["weights"].items():
            entry, folder = result["models"][key], ROOT / "checkpoints/relation" / key
            stored = sha256(folder / "model.safetensors")
            need(stored == weights == entry["weights_sha256"], f"relation {key}: other weights")
            need(sha256(folder / "gate.json") == frozen["gates"][key], f"relation {key}: the limits changed")
            limit = json.loads((folder / "gate.json").read_text())["replace_threshold"]
            need(limit == entry["replace_threshold"], f"relation {key}: another limit than the frozen one")
            said = [
                "REPLACES" if p[3] >= limit else names[max(range(3), key=lambda i, p=p: p[i])]
                for p in (row[key] for row in rows)
            ]
            other = [s for s, t in zip(said, truth, strict=True) if t != "REPLACES"]
            changed = [s for s, t in zip(said, truth, strict=True) if t == "REPLACES"]
            each = f1_score(truth, said, labels=names, average=None, zero_division=0)
            found[key] = {
                "macro_f1": sum(each) / 4,
                "accuracy": sum(s == t for s, t in zip(said, truth, strict=True)) / len(truth),
                "wrong_replacements": other.count("REPLACES") / len(other),
                "replaces_recall": changed.count("REPLACES") / len(changed),
            }
            for measure, value in found[key].items():
                same = abs(value - entry[split][measure]) < 1e-9
                need(same, f"relation {key}: {measure} on {split} does not follow from the scores")
            for name, value in zip(names, each, strict=True):
                same = abs(value - entry[split]["f1"][name]) < 1e-9
                need(same, f"relation {key}: F1 of {name} on {split} does not follow from the scores")
        for model in ("kabir", "kabir_base"):
            for measure, said_mean in result["summary"][model][split].items():
                values = [found[f"{model}/seed{s}"][measure] for s in frozen["seeds"]]
                same = abs(statistics.mean(values) - said_mean["mean"]) < 1e-9 and (
                    len(values) == 1 or abs(statistics.stdev(values) - said_mean["std"]) < 1e-9
                )
                need(same, f"relation: mean or spread of {measure} of {model} on {split} is wrong")
        count += len(rows)
    return f"{len(frozen['weights'])} relation models recomputed on {count} pairs"


def check_timeline_results() -> str:
    if not (ROOT / TIMELINES).exists():
        need(not (ROOT / TIMELINES_TUNED).exists(), "timeline limits are chosen, but there is no final test")
        need(re.search(r"^\W*G9\b", (ROOT / "GAPS.md").read_text(), re.M), "no timeline result and no gap G9")
        return "no timeline test (gap G9)"
    result, tuned = read_json(TIMELINES), read_json(TIMELINES_TUNED)
    need(
        result.get("kind") == "final" and result.get("git_dirty") is False,
        "timelines: not a clean final test",
    )
    need(
        result["tuned_sha256"] == sha256(ROOT / TIMELINES_TUNED), "the timeline limits changed after the test"
    )
    need(
        tuned["relation_frozen_sha256"] == sha256(ROOT / RELATION_FROZEN), "timelines: other relation models"
    )
    data = sha256(ROOT / "data/processed/timelines_test.jsonl")
    need(tuned["data_sha256"]["test"] == data, "the test timelines changed")
    run("git", "cat-file", "-e", f"{result['git_commit']}^{{commit}}")
    outcomes = "results/final/predictions/timelines.json"
    need(result["outcomes_sha256"] == sha256(ROOT / outcomes), "timelines: the saved outcomes changed")
    raw, number = read_json(outcomes), len(rows_of("data/processed/timelines_test.jsonl"))
    ablations = {"no_versions", "no_merging_or_linking"}
    app = f"kabir/seed{read_json(RELATION_FROZEN)['app_seed']}"
    need(result["app_model"] == app, "timelines: another model of the app")
    for name in set(tuned["chosen"]) | ablations:
        chosen, used = tuned["chosen"][app if name in ablations else name], result["limits"].get(name, {})
        need(all(used.get(k) == chosen[k] for k in ("floor", "high")), f"timelines {name}: other limits")
    for view, systems in raw.items():
        need(set(systems) == set(tuned["chosen"]) | ablations, f"timelines: a system is missing in {view}")
        for name, rows in systems.items():
            need(len(rows) == number == result["timelines"], f"timelines {name}: a timeline is missing")
            for measure, value in result["systems"][name][view].items():
                if measure != "questions":
                    values = [v for row in rows for v in row[measure]]
                    same = abs(sum(values) / len(values) - value) < 1e-9
                    need(same, f"timelines {name}: {measure} does not follow from the outcomes")
    from montara.evaluation.timelines import conclusions

    again = json.loads(json.dumps(conclusions(raw, app)))
    need(
        again == {k: result[k] for k in again},
        "timelines: means or intervals do not follow from the outcomes",
    )
    return f"{len(result['systems'])} systems on {number} timelines recomputed"


# 4 -----------------------------------------------------------------------------------------------
def check_no_smoke() -> str:
    summary = read_json(SUMMARY)
    need(summary.get("kind") == "final", "the summary is not final")
    need("smoke" not in json.dumps(summary).lower(), "the summary mentions smoke")
    for path in (ROOT / "results/final").rglob("*.json"):
        need('"kind": "smoke"' not in path.read_text(encoding="utf-8"), f"{path.name} is a smoke result")
    for name, text in documents().items():
        need("results/smoke" not in text, f"{name} refers to results/smoke")
    for path in (ROOT / "dashboard/src").rglob("*.ts*"):
        need("results/smoke" not in path.read_text(encoding="utf-8"), f"{path.name} refers to results/smoke")
    return "summary, documents and dashboard use final results only"


# 5 -----------------------------------------------------------------------------------------------
def check_numbers() -> str:
    """docs/generated/numbers.json lists every measured number: {file, key, format, scale, text},
    with `source` when it does not come from the main result file.

    Every other decimal or percentage in a document must be listed, with its source, in
    docs/generated/allowed_numbers.json: {"<file>": {"<number>": "<where it comes from>"}}.
    """
    entries = read_json("docs/generated/numbers.json")
    allowed = read_json("docs/generated/allowed_numbers.json")
    need(entries, "no measured number is listed")
    texts = documents()
    listed: dict[str, set[str]] = {name: set() for name in texts}
    contents: dict[str, dict] = {SUMMARY: read_json(SUMMARY)}
    for entry in entries:
        source = entry.get("source", SUMMARY)
        need(SOURCES.fullmatch(source), f"{source} is not an accepted source of measured numbers")
        if source not in contents:
            contents[source] = read_json(source)
        value = dig(contents[source], entry["key"])
        need(isinstance(value, int | float) and math.isfinite(value), f"{entry['key']} is not a number")
        fresh = format(value * entry.get("scale", 1), entry["format"]) + entry.get("suffix", "")
        need(fresh == entry["text"], f"{entry['file']}: {entry['text']} should be {fresh} ({entry['key']})")
        need(fresh in texts[entry["file"]], f"{entry['file']} does not contain {fresh} ({entry['key']})")
        listed[entry["file"]].update(n.replace(" ", "") for n in NUMBER.findall(fresh))
    for name, text in texts.items():
        text = re.sub(r"https?://\S+|arXiv:?\s?\d{4}\.\d{5}|\b\d{4}\.\d{5}\b", " ", text)
        for number in NUMBER.findall(text):
            number = number.replace(" ", "").replace("\u00a0", "")
            known = number in listed[name] or allowed.get(name, {}).get(number)
            need(known, f"{name} has {number}, which is neither measured nor explained")
    return f"{len(entries)} numbers in the documents match the results; no unexplained decimals"


# 6 and 7 -----------------------------------------------------------------------------------------
class Server:
    """The real app with the real trained gate, on a temporary vault, never the user's."""

    def __enter__(self) -> Server:
        self.folder = tempfile.TemporaryDirectory(dir=ROOT / ".cache")
        self.db = Path(self.folder.name) / "verify.db"
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        code = (
            "import uvicorn; from montara.api.app import create_app; "
            f"uvicorn.run(create_app(db_path={str(self.db)!r}, smoke=False), host='127.0.0.1', "
            f"port={self.port}, log_level='warning')"
        )
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "HF_HUB_OFFLINE": "1"}
        env.pop("MONTARA_SMOKE", None)
        self.url = f"http://127.0.0.1:{self.port}"
        self.process = subprocess.Popen([PY, "-c", code], cwd=ROOT, env=env)
        try:
            for _ in range(240):
                need(self.process.poll() is None, "the API stopped while starting")
                try:
                    self.health = self.call("GET", "/api/health")
                    return self
                except OSError:
                    time.sleep(0.5)
            raise Failed("the API did not start in 2 minutes")
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *_: object) -> None:
        self.process.terminate()
        try:
            self.process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.folder.cleanup()

    def call(self, method: str, path: str, body: dict | None = None) -> dict:
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(
            self.url + path, data=data, method=method, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(request, timeout=180) as reply:
                return json.load(reply)
        except urllib.error.HTTPError as error:
            raise Failed(f"{method} {path} returned {error.code}: {error.read()[:300]!r}") from None


KEEPERS = (
    "I adopted a grey kitten called Bruno last Saturday and he sleeps on my desk.",
    "My sister Meena is getting married in Jaipur on 14 February.",
    "I started a new job as a pharmacist at the city hospital this week.",
    "I moved to Pune last month, so my old address is wrong now.",
)


QUESTIONS = dict(
    zip(
        KEEPERS,
        (
            ("What is my kitten called?", "Bruno"),
            ("Where is my sister Meena getting married?", "Jaipur"),
            ("What is my job?", "pharmacist"),
            ("Where do I live?", "Pune"),
        ),
        strict=True,
    )
)


def check_api() -> str:
    """The app uses the evaluated Kabir file, gives its real scores, and the memory works from end to end."""
    result = read_json(SUMMARY)
    wanted = f"kabir/seed{result['app_seed']}"
    texts = {r["id"]: r["text"] for r in rows_of("data/processed/keep_test.jsonl")}
    scored = rows_of("results/final/predictions/distillation.jsonl")[::50]
    with Server() as api:
        health = api.health
        need(health["status"] == "ok" and health["gate_ready"], f"health is {health}")
        need(not health["smoke"] and not health["demo"], "the app is using demo rules")
        model = health["model"]
        tested = result["models"][wanted]
        need(model["weights_sha256"] == tested["weights_sha256"], "the app has other weights")
        need(model["display_name"] == tested["display_name"], "the app shows another name")
        for row in scored:
            reply = api.call("POST", "/api/messages", {"text": texts[row["id"]], "source": "user"})
            need(abs(reply["keep"] - row[wanted]) < 1e-3, f"{row['id']}: {reply['keep']} != {row[wanted]}")
            kept = row[wanted] >= tested["keep_threshold"]
            need((reply["decision"] == "stored") == kept, f"{row['id']}: decision {reply['decision']}")
        stored = []
        for text in KEEPERS:
            if api.call("POST", "/api/messages", {"text": text, "source": "user"})["decision"] == "stored":
                stored.append(text)
        need(stored, "none of the ordinary facts was stored")
        # A statement is stored, not searched for, so the Chat is asked a real question about the stored fact.
        question, word = QUESTIONS[stored[0]]
        chat = api.call("POST", "/api/chat", {"message": question})
        need(any(m["text"] == stored[0] for m in chat["memories"]), "a stored memory was not retrieved")
        need(word in chat["answer"], f"the Chat answered {question!r} with {chat['answer']!r}")
        vault = api.call("GET", "/api/memories?limit=200")["items"]
        memory = next(m for m in vault if m["text"] == stored[0])
        api.call("POST", f"/api/memories/{memory['id']}/archive")
        found = api.call("POST", "/api/chat", {"message": question})["memories"]
        need(all(m["id"] != memory["id"] for m in found), "an archived memory is still used")
        api.call("POST", f"/api/memories/{memory['id']}/restore")
        need(api.call("GET", f"/api/memories/{memory['id']}/history"), "the memory has no history")
        audit = api.call("POST", "/api/audit/verify", {})
        need(audit["ok"] and audit["length"] > 0, f"audit chain: {audit}")
        return (
            f"evaluated weights loaded; {len(scored)} scores equal the test scores; store, find, archive, "
            f"restore and audit work; {audit['length']} audit entries"
        )


def check_tampering() -> str:
    with Server() as api:
        for text in KEEPERS:
            api.call("POST", "/api/messages", {"text": text, "source": "user"})
        need(api.call("POST", "/api/audit/verify", {})["ok"], "the chain was broken before the change")
        with sqlite3.connect(api.db, timeout=30) as database:
            row = database.execute("SELECT idx, payload FROM audit ORDER BY idx LIMIT 1").fetchone()
            changed = json.dumps({**json.loads(row[1]), "changed_by": "verify_all"})
            database.execute("UPDATE audit SET payload = ? WHERE idx = ?", (changed, row[0]))
        database.close()
        after = api.call("POST", "/api/audit/verify", {})
        need(not after["ok"], "a changed audit entry was NOT detected")
        return f"one changed entry was detected at index {after['first_bad_index']}"


# 8 -----------------------------------------------------------------------------------------------
PAGES = ["#/chat", "#/distillation", "#/safety", "#/timeline", "#/vault"]


def check_dashboard() -> str:
    folder = ROOT / "dashboard"
    run("npm", "ci", cwd=folder)
    run("npm", "run", "typecheck", cwd=folder)
    run("npm", "run", "build", cwd=folder)
    from playwright.sync_api import sync_playwright

    problems: list[str] = []
    with Server() as api, sync_playwright() as play:
        browser = play.chromium.launch()
        for width in (1440, 390):
            page = browser.new_page(viewport={"width": width, "height": 900})
            page.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: problems.append(str(e)))
            page.on("requestfailed", lambda r: problems.append(f"failed request {r.url}"))
            page.on("request", lambda r: None if r.url.startswith(api.url) else problems.append(r.url))
            page.goto(api.url)
            page.wait_for_selector("h1")
            links = page.eval_on_selector_all("a[href^='#/']", "all => all.map(a => a.getAttribute('href'))")
            pages = list(dict.fromkeys(links))
            need(sorted(pages) == PAGES or width == 390, f"expected {PAGES}, found {pages}")
            if width == 1440:
                routes = pages
            titles = set()
            for route in routes:
                page.goto("about:blank")
                page.goto(f"{api.url}/{route}")
                page.wait_for_selector("h1")
                page.wait_for_load_state("networkidle")
                titles.add(page.locator("h1").first.inner_text())
                body = page.locator("body").inner_text()
                need("demo rules" not in body.lower(), f"{route} shows the demo banner")
                need("Not measured" not in body, f"{route} at {width}px shows a value that is not measured")
            need(len(titles) == len(PAGES), f"the pages do not have different titles: {titles}")
        browser.close()
    need(not problems, f"browser problems: {problems[:5]}")
    return "clean install and build; 5 pages at 2 widths, no console errors, no outside requests"


# 9 -----------------------------------------------------------------------------------------------
def check_deliverables() -> str:
    for name in DELIVERABLES:
        path = ROOT / name
        need(path.exists() and path.stat().st_size > 500, f"missing or empty: {name}")
    for name, text in documents().items():
        found = LEFTOVER.search(COLLEGE_FIELD.sub("", text))
        need(not found, f"{name} still contains '{found and found.group(0)}'")
    from pptx import Presentation

    slides = list(Presentation(str(ROOT / "docs/slides.pptx")).slides)
    need(12 <= len(slides) <= 15, f"{len(slides)} slides; 12 to 15 are required")
    empty = [
        i
        for i, s in enumerate(slides, 1)
        if not (s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip())
    ]
    need(not empty, f"slides without speaker notes: {empty}")
    guide = (ROOT / "docs/VIVA_GUIDE.md").read_text(encoding="utf-8")
    asked = len(re.findall(r"(?m)^#{2,5}\s*Q\d+|^\*\*Q\d+", guide))
    need(asked >= 40, f"the viva guide has {asked} questions; 40 are required")
    need("Claude Code" in document_text(ROOT / "docs/report.docx"), "the AI-assistance statement is missing")
    shots = list((ROOT / "docs/screenshots").glob("*.png"))
    need(len(shots) >= len(PAGES), f"only {len(shots)} screenshots")
    return f"{len(DELIVERABLES)} deliverables; {len(slides)} slides with notes; {asked} viva questions"


# 10 ----------------------------------------------------------------------------------------------
def fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as reply:
        return reply.read()


def arxiv_records(ids: list[str]) -> dict[str, tuple[str, str, list[str]]]:
    """Title, year of the first version and authors of each paper."""
    feed = ElementTree.fromstring(
        fetch("https://export.arxiv.org/api/query?max_results=100&id_list=" + ",".join(ids))
    )
    atom, found = "{http://www.w3.org/2005/Atom}", {}
    for entry in feed.findall(atom + "entry"):
        number = re.search(r"(\d{4}\.\d{5})", entry.findtext(atom + "id", ""))
        if number:
            names = [a.findtext(atom + "name", "") for a in entry.findall(atom + "author")]
            year = entry.findtext(atom + "published", "")[:4]
            found[number.group(1)] = (entry.findtext(atom + "title", ""), year, names)
    return found


def datacite_records(ids: list[str]) -> dict[str, tuple[str, str, list[str]]]:
    """The same from the official DOI record that arXiv registers for every paper."""
    base, found = "https://api.datacite.org/dois", {}
    dois = urllib.parse.quote(",".join(f"10.48550/arxiv.{i}" for i in ids))
    records = json.loads(fetch(f"{base}?page%5Bsize%5D=100&ids={dois}"))["data"]
    answered = {r["attributes"]["doi"].split("arxiv.")[1] for r in records}
    for number in set(ids) - answered:  # the common answer can be incomplete, so ask for these one by one
        try:
            records.append(json.loads(fetch(f"{base}/10.48550/arxiv.{number}"))["data"])
        except urllib.error.HTTPError as error:
            if error.code != 404:  # 404: there really is no such paper
                raise
    for record in records:
        about = record["attributes"]
        first = min(d["date"] for d in about["dates"] if d["dateType"] == "Submitted")
        names = [f"{a.get('givenName', '')} {a.get('familyName') or a['name']}" for a in about["creators"]]
        found[about["doi"].split("arxiv.")[1]] = (about["titles"][0]["title"], first[:4], names)
    return found


def check_references() -> str:
    references = read_json("docs/report/references.json")
    references = references["references"] if isinstance(references, dict) else references
    need(references, "no references")
    ids = {}
    for item in references:
        match = re.fullmatch(r"https://arxiv\.org/abs/(\d{4}\.\d{5})", item.get("link", ""))
        need(match, f"reference without a confirmed arXiv link: {item.get('title')}")
        ids[match.group(1)] = item
    try:
        source, records = "arXiv", arxiv_records(list(ids))
    except (OSError, ElementTree.ParseError):  # arXiv limits how often it may be asked
        try:
            source, records = "DataCite (the registry of arXiv's DOIs)", datacite_records(list(ids))
        except (OSError, ValueError) as error:
            raise Failed(f"neither arXiv nor DataCite could be reached: {error}") from error

    def plain(text: str) -> str:
        return re.sub(r"\W+", " ", text).strip().lower()

    for number, item in ids.items():
        need(number in records, f"{source} has no record {number}")
        title, year, authors = records[number]
        need(plain(item["title"]) == plain(title), f"{number}: title differs from {source}")
        need(str(item["year"]) == year, f"{number}: year differs")
        names = [plain(name) for name in authors]
        first = item["authors"][0] if isinstance(item["authors"], list) else item["authors"]
        need(
            plain(first).split()[-1] in " ".join(names) or names[0] in plain(first),
            f"{number}: author differs",
        )
    for name, text in documents().items():
        unknown = set(re.findall(r"\b(2[0-9]{3}\.\d{5}|1[0-9]{3}\.\d{5})\b", text)) - set(ids)
        need(not unknown, f"{name} cites papers that are not in references.json: {sorted(unknown)}")
    return f"{len(ids)} references match their records at {source}"


# 11 ----------------------------------------------------------------------------------------------
def gap_ids() -> list[str]:
    return re.findall(r"(?m)^- \*\*(G\d+)\.", (ROOT / "GAPS.md").read_text(encoding="utf-8"))


def check_gaps() -> str:
    text = document_text(ROOT / "docs/report.docx")
    start = max(text.rfind("\nLimitations"), text.rfind(" Limitations\n"))
    need(start >= 0, "the report has no Limitations heading")
    missing = [g for g in gap_ids() if not re.search(rf"\b{g}\b", text[start:])]
    need(not missing, f"gaps missing from the report's limitations: {missing}")
    return f"all {len(gap_ids())} gaps are in the report's limitations"


CHECKS = (
    ("tests and lint", check_tests),
    ("frozen data and leakage", check_data),
    ("final results complete", check_results),
    ("no smoke results used", check_no_smoke),
    ("document numbers match results", check_numbers),
    ("API end-to-end", check_api),
    ("audit tampering detected", check_tampering),
    ("dashboard", check_dashboard),
    ("deliverables", check_deliverables),
    ("references", check_references),
    ("gaps in limitations", check_gaps),
)


def agreed_gap(number: int) -> str | None:
    known = set(gap_ids())
    for path in sorted((ROOT / "reviews").glob("*.md")):
        for gap, check in re.findall(
            r"(?m)^AGREED GAP: (G\d+) for check (\d+)\b", path.read_text(encoding="utf-8")
        ):
            if int(check) == number and gap in known:
                return f"{gap}, agreed in reviews/{path.name}"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--only", type=int, nargs="+", choices=range(1, len(CHECKS) + 1))
    only = parser.parse_args().only
    failures = gaps = 0
    for number, (name, check) in enumerate(CHECKS, 1):
        if only and number not in only:
            continue
        try:
            status, detail = "PASS", check()
        except Exception as error:  # a crash in a check is a failure, never a pass
            detail = " ".join(f"{type(error).__name__}: {error}".removeprefix("Failed: ").split())[:900]
            gap = agreed_gap(number)
            status = "GAP " if gap else "FAIL"
            detail = f"{gap}: {detail}" if gap else detail
            gaps += bool(gap)
            failures += not gap
        print(f"[{number:2}/{len(CHECKS)}] {status} {name}: {detail}", flush=True)
    if only:
        print("PARTIAL RUN: this does not count as the final check")
        return 1
    print(f"RESULT: {'FAIL' if failures else 'PASS'} ({failures} failed, {gaps} agreed gaps)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
