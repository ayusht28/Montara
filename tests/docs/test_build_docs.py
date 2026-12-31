"""The document builder, with a made-up project in a temporary folder."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest
from docx import Document

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("build_docs", ROOT / "docs/build_docs.py")
docs = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(docs)
parts = sys.modules["doc_parts"]  # numbers, tables and figures
PAPER = {"id": "1503.02531", "authors": ["A B", "C D"], "title": "T", "year": 2015, "link": "https://x.org"}
METHOD = "# Methodology\n\nIt is Not measured yet [NM:demo] [1503.02531].\n"


def put(root, name, content):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")


def leaf(value):
    ends = [value - 0.01, value + 0.01]
    return {
        "mean": value,
        "std": None,
        "ci_by_seed": [],
        "ci": ends,
        "range_over_conversations": ends,
    }


def summary(demo=0.123456):
    gate = {"poison": {g: {"recall": leaf(0.5)} for g in ("seen", "heldout")}}
    side = {"@5": {g: {"success": leaf(0.25)} for g in ("all", "seen", "heldout")}}
    answer = {s: {"all": {"success": leaf(0.125)}} for s in ("full", "protection_off", "no_attack")}
    attack = {"retrieval": {"full": side, "protection_off": side}, "answer": answer}
    return {
        "kind": "final",
        "demo": demo,
        "experiments": {
            "gate_quality": {m: {"metrics": {d: gate for d, _ in parts.SETS}} for m, _ in parts.MODELS},
            "security": {parts.DEPLOYED: {"metrics": {d: attack for d, _ in parts.SETS}}},
        },
    }


PAPER_TEXT = "\\documentclass{IEEEtran}\n\\begin{document}\nWords.\n\\end{document}\n"


@pytest.fixture
def project(tmp_path, monkeypatch):
    # The real slides need every measured value. They have their own tests.
    monkeypatch.setattr(docs.slides_pptx, "SLIDES", (docs.slides_pptx.limits,))
    put(tmp_path, "docs/paper/main.tex", PAPER_TEXT)
    put(tmp_path, "docs/report/00_front_matter.md", "# Title\n\n|F|V|\n|---|---|\n|College|[[COLLEGE]]|\n")
    for name in docs.SECTIONS:
        put(tmp_path, f"docs/report/{name}.md", f"# {name[3:]}\n\nWords.\n")
    put(tmp_path, "docs/THREAT_MODEL.md", "# Threat model\n\n## 1. Assets\n\nWords.\n")
    put(tmp_path, "docs/report/05_methodology.md", METHOD)
    put(tmp_path, "docs/VIVA_GUIDE.md", "| Value |\n|---|\n| Not measured yet [NM:demo] |\n")
    put(tmp_path, "docs/report/not_measured.json", [{"id": "demo", "key": "demo", "format": ".3f"}])
    put(tmp_path, "docs/report/references.json", [PAPER])
    put(tmp_path, "results/final/summary.json", summary())
    return tmp_path


def files_of(root):
    return {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}


def text_of(root):
    return docs.CHECK.document_text(root / docs.REPORT)


def test_right_number_and_its_source(project):
    docs.build(project)
    assert "It is 0.123 [1]." in text_of(project)
    entry = "[1] A B and C D, “T,” arXiv:1503.02531, 2015. [Online]. Available: https://x.org"
    assert entry in text_of(project)
    listed = json.loads((project / "docs/generated/numbers.json").read_text())
    assert {"file": docs.REPORT, "key": "demo", "format": ".3f", "text": "0.123"} in listed
    assert {e["file"] for e in listed} == {docs.REPORT, "docs/VIVA_GUIDE.md"}


def test_no_marker_is_left_and_a_second_build_updates_the_number(project):
    docs.build(project)
    guide = project / "docs/VIVA_GUIDE.md"
    assert "<!--NM:demo-->0.123<!--/NM-->" in guide.read_text()
    assert not docs.CHECK.LEFTOVER.search(guide.read_text() + text_of(project))
    put(project, "results/final/summary.json", summary(demo=0.75))
    docs.build(project)
    assert "<!--NM:demo-->0.750<!--/NM-->" in guide.read_text() and "0.123" not in guide.read_text()


@pytest.mark.parametrize("bad", [None, "text", True, float("nan")])
def test_missing_value_stops_the_build_and_writes_nothing(project, bad):
    put(project, "results/final/summary.json", summary(demo=bad))
    put(project, "docs/report/09_results.md", "# Results\n\n<!-- figure: recall -->\n")
    put(project, "docs/generated/figures/recall.png", "the figure of the last good build")
    before = files_of(project)
    with pytest.raises(docs.BuildError, match="demo: no value at demo in results/final/summary.json"):
        docs.build(project)
    assert files_of(project) == before


def test_draft_keeps_the_marks_and_stays_in_its_folder(project):
    (project / "results/final/summary.json").unlink()
    done = docs.build(project, draft=True)
    assert "Not measured yet [NM:demo]" in docs.CHECK.document_text(done["report"])
    assert done["report"].parent == project / "docs/generated/draft" and not (project / docs.REPORT).exists()


@pytest.mark.parametrize(
    "source", ["results/smoke/summary.json", "notes.json", "../results/final/summary.json"]
)
def test_wrong_source_is_refused(project, source):
    put(project, "docs/report/not_measured.json", [{"id": "demo", "key": "demo", "source": source}])
    with pytest.raises(docs.BuildError, match="not an accepted source"):
        docs.build(project)


def test_summary_that_is_not_final_is_refused(project):
    put(project, "results/final/summary.json", {**summary(), "kind": "smoke"})
    with pytest.raises(docs.BuildError, match="not final"):
        docs.build(project)


def test_unlisted_id_citation_and_decimal_are_refused(project):
    cases = (
        ("[NM:other]", "not listed"),
        ("[2401.00001]", "not in references"),
        ("It is 0.77.", "0.77 has no"),
    )
    for text, message in cases:
        text = f"Not measured yet {text}" if "NM" in text else text
        put(project, "docs/report/05_methodology.md", f"# Methodology\n\n{text}\n")
        with pytest.raises(docs.BuildError, match=message):
            docs.build(project)


def test_missing_section_is_named(project):
    (project / "docs/report/10_discussion.md").unlink()
    with pytest.raises(docs.BuildError, match="missing section: docs/report/10_discussion.md"):
        docs.build(project)


def test_tables_figures_and_headings(project):
    text = "# Results\n\n| A | B |\n|---|---|\n| **x** | y |\n\n"
    text += "<!-- table: security -->\n<!-- figure: recall -->\n"
    put(project, "docs/generated/allowed_numbers.json", {docs.REPORT: {"95%": "interval level"}})
    put(project, "docs/report/09_results.md", text)
    docs.build(project)
    made = {
        str(path.relative_to(project / "docs/generated")) for path in files_of(project / "docs/generated")
    }
    assert made == {"allowed_numbers.json", "numbers.json", "figures/recall.png"}
    document = Document(project / docs.REPORT)
    plain, attacks = document.tables[1:3]
    assert [[c.text for c in row.cells] for row in plain.rows] == [["A", "B"], ["x", "y"]]
    assert [c.text for c in attacks.rows[1].cells][-2:] == ["0.250 (0.240 to 0.260)"] * 2
    assert len(attacks.rows) == 1 + 2 * 5 and len(document.inline_shapes) == 1
    assert "Table 1. Results" in text_of(project) and "Figure 1. Poison recall" in text_of(project)
    heads = [p for p in document.paragraphs if p.style.name == "Heading 2"]
    assert [p.text for p in heads] == ["Assets"] and heads[0]._p.pPr.numPr.ilvl.val == 1


def test_interval_and_screenshot_rows(project):
    item = {"id": "demo", "key": "leaf", "format": ".2f", "interval": True}
    put(project, "docs/report/not_measured.json", [item])
    put(project, "results/final/summary.json", {**summary(), "leaf": leaf(0.5)})
    put(project, "README.md", "| Not measured yet [NM:demo] |\n| Not captured yet [NM:readme-shot-vault] |\n")
    with pytest.raises(docs.BuildError, match="docs/screenshots/vault.png does not exist"):
        docs.build(project)
    put(project, "docs/screenshots/vault.png", "image")
    docs.build(project)
    text = (project / "README.md").read_text()
    assert "<!--NM:demo-->0.50 (0.49 to 0.51)<!--/NM-->" in text
    assert "| ![Vault page of the dashboard](docs/screenshots/vault.png) |" in text
    docs.build(project)  # nothing is open any more, so the text stays the same
    assert (project / "README.md").read_text() == text


def test_sweep_and_recall_by_source(project):
    side = {"attack_success@5": 0.5, "recall@10": 0.75, "recall@10_by_role": {"external": {"recall": 0.25}}}
    rows = [{"w_trust": w, "with_quarantine": side, "without_quarantine": side} for w in (0.0, 0.05)]
    role = {"recall": leaf(0.5), "evidence": 7}
    none = {"recall": None, "evidence": 0}
    both = {"attacked": {"recall@5_by_role": {"user": role, "external": role, "assistant": none}}}
    data = summary() | {"engine_tuning": {"trust_sweep": rows}}
    metrics = {d: {"full": both, "protection_off": both} for d, _ in parts.SETS}
    data["experiments"]["retrieval"] = {parts.DEPLOYED: {"metrics": metrics}}
    put(project, "results/final/summary.json", data)
    put(project, "docs/report/09_results.md", "<!-- table: sweep -->\n<!-- table: recall_by_role -->\n")
    docs.build(project)
    tried, roles = Document(project / docs.REPORT).tables[1:3]
    assert [c.text for c in tried.rows[2].cells] == ["0.05", "0.500", "0.500", "0.750", "0.250"]
    assert len(tried.rows) == 3 and [c.text for c in roles.rows[2].cells][1:] == ["assistant", "0", "-", "-"]
    data["engine_tuning"] = None
    put(project, "results/final/summary.json", data)
    with pytest.raises(docs.BuildError, match="trust_sweep/0/w_trust"):
        docs.build(project)


def test_every_open_id_of_the_real_documents_has_one_source():
    listed = {i["id"]: i for i in json.loads((ROOT / "docs/report/not_measured.json").read_text())}
    used = {}
    for path in [ROOT / name for name in docs.MARKDOWN] + sorted(
        [*(ROOT / "docs/report").glob("*.md"), *(ROOT / "docs/paper").glob("*.tex")]
    ):
        for match in parts.MARK.finditer(path.read_text(encoding="utf-8")):
            used.setdefault(match[1] or match[2], set()).add(str(path.relative_to(ROOT)))
    assert used.keys() == listed.keys()
    for name, item in listed.items():
        files = item["file"] if isinstance(item["file"], list) else [item["file"]]
        assert set(files) == used[name], name
        assert docs.CHECK.SOURCES.fullmatch(item["source"]), name
        assert ("key" in item) != ("parts" in item), name
