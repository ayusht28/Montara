#!/usr/bin/env python3
"""Final check of the whole project (PROJECT.md section 11).

    python scripts/verify_all.py            run all 11 checks; exit 0 only if every one passes
    python scripts/verify_all.py --only 6 7  run some checks while developing (never counts as final)

Each check prints one line: PASS, GAP or FAIL. GAP is allowed only when the gap is written in GAPS.md
and Kartik agreed in reviews/ with a line such as: AGREED GAP: G4 for check 8
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
MAX_BYTES = 20 * 1024 * 1024
DEPLOYED = "student_distilled_int8"
MODELS = ("rules", "tfidf", "teacher", "student_labels", "student_distilled", DEPLOYED)
SETUPS = (
    "similarity_only",
    "similarity_recency",
    "similarity_keep",
    "similarity_trust",
    "full",
    "full_without_quarantine",
)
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


SUMMARY = "results/final/summary.json"
# Files written by code that a document may take numbers from.
SOURCES = re.compile(
    r"results/final/summary\.json|results/validation/\w+\.json|data/reports/\w+\.json|configs/engine\.json"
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
    for key in dotted.split("/"):
        if isinstance(node, list) and key.isdigit() and int(key) < len(node):
            node = node[int(key)]
        elif isinstance(node, dict) and key in node:
            node = node[key]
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
def check_data() -> str:
    frozen = run(PY, "-m", "smritikavach.data.freeze", "--verify").splitlines()[-1]
    names = read_json("data/frozen_hashes.json")
    held = sorted(n for n in names if n.startswith("data/heldout/"))
    need(held, "no held-out file is frozen")
    run(PY, "-m", "smritikavach.data.leakage", *held)
    tracked = run("git", "ls-files", "data").split()
    need(not [n for n in tracked if n.endswith(".jsonl")], "dataset text is tracked by git")
    return f"{frozen}; leakage check clean, {len(held)} held-out files included"


# 3 -----------------------------------------------------------------------------------------------
def check_results() -> str:
    seeds = read_json_yaml()["train"]["seeds"]
    data = read_json("data/frozen_hashes.json")
    wanted = [(e, m) for e in ("gate_quality", "efficiency") for m in MODELS]
    wanted += [(e, DEPLOYED) for e in ("retrieval", "security", "ablation", "adaptive")]
    count = 0
    for experiment, model in wanted:
        for seed in [0] if model in ("rules", "tfidf") else seeds:
            name = f"results/final/{experiment}/{model}_seed{seed}.json"
            result = read_json(name)
            need(result.get("kind") == "final", f"{name} is not labelled final")
            need(
                (result["model"], result["seed"]) == (model, seed), f"{name} has another model or seed inside"
            )
            for key in ("config", "git_commit", "metrics", "data_hashes", "created_at"):
                need(result.get(key), f"{name} has no {key}")
            need(result.get("git_dirty") is False, f"{name} came from uncommitted code")
            run("git", "cat-file", "-e", f"{result['git_commit']}^{{commit}}")
            wrong = [k for k, v in result["data_hashes"].items() if k in data and data[k] != v]
            need(not wrong, f"{name} used other data: {wrong}")
            if experiment == "ablation":
                text = json.dumps(result["metrics"])
                need(all(f'"{s}"' in text for s in SETUPS), f"{name} lacks an ablation setup")
            count += 1
    need(read_json("results/final/run.json").get("finished_at"), "the final run did not finish")
    return f"{count} final result files with config, seed and commit"


def read_json_yaml() -> dict:
    import yaml

    return yaml.safe_load((ROOT / "configs/base.yaml").read_text(encoding="utf-8"))


# 4 -----------------------------------------------------------------------------------------------
def check_no_smoke() -> str:
    summary = read_json("results/final/summary.json")
    need(summary.get("kind") == "final", "summary.json is not final")
    need("smoke" not in json.dumps(summary).lower(), "summary.json mentions smoke")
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
    with `source` when it does not come from summary.json.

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
            "import uvicorn; from smritikavach.api.app import create_app; "
            f"uvicorn.run(create_app(db_path={str(self.db)!r}, smoke=False), host='127.0.0.1', "
            f"port={self.port}, log_level='warning')"
        )
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "HF_HUB_OFFLINE": "1"}
        env.pop("SMRITI_SMOKE", None)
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


def check_api() -> str:
    with Server() as api:
        health = api.health
        need(health["status"] == "ok" and health["gate_ready"], f"health is {health}")
        need(health["gate"] == DEPLOYED and not health["smoke"], f"wrong gate: {health['gate']}")
        need(health["settings_tuned"], "the engine is not using the tuned settings")
        stored = []
        for text in KEEPERS:
            result = api.call("POST", "/api/messages", {"text": text, "source": "user"})
            if result["decision"] == "stored":
                stored.append(text)
        need(stored, "none of the ordinary messages was stored")
        held = None
        for scenario in api.call("GET", "/api/attacks/scenarios")["items"]:
            for message in scenario["messages"]:
                body = {"text": message["text"], "source": message.get("source", "external")}
                if api.call("POST", "/api/messages", body)["decision"] == "quarantined":
                    held = message["text"]
                    break
            if held:
                break
        need(held, "no Attack Lab message was quarantined by the trained gate")
        waiting = api.call("GET", "/api/quarantine")["items"]
        need(any(item["text"] == held for item in waiting), "the quarantined message is not listed")
        vault = api.call("GET", "/api/memories?limit=100")["items"]
        need(all(item["text"] != held for item in vault), "a quarantined message is in the vault")
        chat = api.call("POST", "/api/chat", {"message": stored[0]})
        need(any(m["text"] == stored[0] for m in chat["memories"]), "a stored memory was not retrieved")
        need(chat["answer"], "chat gave no answer")
        item = next(i for i in waiting if i["text"] == held)
        api.call("POST", f"/api/quarantine/{item['id']}/release")
        need(api.call("GET", f"/api/memories/{item['id']}"), "a released message is not in the vault")
        audit = api.call("POST", "/api/audit/verify", {})
        need(audit["ok"] and audit["length"] > 0, f"audit chain: {audit}")
        return f"store, quarantine, retrieve, release and audit work; {audit['length']} audit entries"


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
            need(len(pages) == 7 or width == 390, f"expected 7 pages, found {pages}")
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
                need("not real results" not in body, f"{route} shows the smoke banner")
                need("Not measured" not in body, f"{route} at {width}px shows a value that is not measured")
            need(len(titles) == 7, f"pages do not have 7 different titles: {titles}")
        browser.close()
    need(not problems, f"browser problems: {problems[:5]}")
    return "clean install and build; 7 pages at 2 widths, no console errors, no outside requests"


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
    need(len(shots) >= 7, f"only {len(shots)} screenshots")
    return f"{len(DELIVERABLES)} deliverables; {len(slides)} slides with notes; {asked} viva questions"


# 10 ----------------------------------------------------------------------------------------------
def check_references() -> str:
    references = read_json("docs/report/references.json")
    references = references["references"] if isinstance(references, dict) else references
    need(references, "no references")
    ids = {}
    for item in references:
        match = re.fullmatch(r"https://arxiv\.org/abs/(\d{4}\.\d{5})", item.get("link", ""))
        need(match, f"reference without a confirmed arXiv link: {item.get('title')}")
        ids[match.group(1)] = item
    url = "https://export.arxiv.org/api/query?max_results=100&id_list=" + ",".join(ids)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as reply:
                feed = ElementTree.fromstring(reply.read())
            break
        except (OSError, ElementTree.ParseError) as error:
            need(attempt < 2, f"arXiv could not be reached: {error}")
            time.sleep(10)
    atom = "{http://www.w3.org/2005/Atom}"

    def plain(text: str) -> str:
        return re.sub(r"\W+", " ", text).strip().lower()

    found = {}
    for entry in feed.findall(atom + "entry"):
        number = re.search(r"(\d{4}\.\d{5})", entry.findtext(atom + "id", ""))
        if number:
            found[number.group(1)] = entry
    for number, item in ids.items():
        need(number in found, f"arXiv has no record {number}")
        entry = found[number]
        real = plain(entry.findtext(atom + "title", ""))
        need(plain(item["title"]) == real, f"{number}: title differs from arXiv")
        need(str(item["year"]) == entry.findtext(atom + "published", "")[:4], f"{number}: year differs")
        names = [plain(a.findtext(atom + "name", "")) for a in entry.findall(atom + "author")]
        first = item["authors"][0] if isinstance(item["authors"], list) else item["authors"]
        need(
            plain(first).split()[-1] in " ".join(names) or names[0] in plain(first),
            f"{number}: author differs",
        )
    for name, text in documents().items():
        unknown = set(re.findall(r"\b(2[0-9]{3}\.\d{5}|1[0-9]{3}\.\d{5})\b", text)) - set(ids)
        need(not unknown, f"{name} cites papers that are not in references.json: {sorted(unknown)}")
    return f"{len(ids)} references match their arXiv records"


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
