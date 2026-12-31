"""The document builder, with a made-up project in a temporary folder."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest
from docx import Document
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("build_docs", ROOT / "docs/build_docs.py")
docs = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(docs)
parts = sys.modules["doc_parts"]  # numbers, tables and figures
sys.path.insert(0, str(Path(__file__).parent))
import made_up  # noqa: E402

PAPER = {"id": "1503.02531", "authors": ["A B", "C D"], "title": "T", "year": 2015, "link": "https://x.org"}
FINAL = "results/final/distillation.json"
METHOD = "# Methodology\n\nIt is Not measured yet [NM:demo] [1503.02531].\n"


def put(root, name, content):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")


def summary(demo=0.123456):
    return {"kind": "final", "demo": demo, **made_up.final()}


PAPER_TEXT = "\\documentclass{IEEEtran}\n\\begin{document}\nWords.\n\\end{document}\n"


@pytest.fixture
def project(tmp_path, monkeypatch):
    # The real slides need every measured value. They have their own tests.
    monkeypatch.setattr(docs.slides_pptx, "SLIDES", (docs.slides_pptx.limits,))
    put(tmp_path, "docs/paper/main.tex", PAPER_TEXT)
    put(tmp_path, "docs/report/00_front_matter.md", "# Title\n\n|F|V|\n|---|---|\n|College|[[COLLEGE]]|\n")
    for name in docs.SECTIONS:
        put(tmp_path, f"docs/report/{name}.md", f"# {name[3:]}\n\nWords.\n")
    put(tmp_path, "docs/report/05_methodology.md", METHOD)
    put(tmp_path, "docs/VIVA_GUIDE.md", "| Value |\n|---|\n| Not measured yet [NM:demo] |\n")
    put(tmp_path, "docs/report/not_measured.json", [{"id": "demo", "key": "demo", "format": ".3f"}])
    put(tmp_path, "docs/report/references.json", [PAPER])
    made_up.write(tmp_path)
    put(tmp_path, FINAL, summary())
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
    put(project, FINAL, summary(demo=0.75))
    docs.build(project)
    assert "<!--NM:demo-->0.750<!--/NM-->" in guide.read_text() and "0.123" not in guide.read_text()


@pytest.mark.parametrize("bad", [None, "text", True, float("nan")])
def test_missing_value_stops_the_build_and_writes_nothing(project, bad):
    put(project, FINAL, summary(demo=bad))
    put(project, "docs/report/08_results.md", "# Results\n\n<!-- figure: test -->\n")
    put(project, "docs/generated/figures/test.png", "the figure of the last good build")
    before = files_of(project)
    with pytest.raises(docs.BuildError, match=f"demo: no value at demo in {FINAL}"):
        docs.build(project)
    assert files_of(project) == before


def test_draft_keeps_the_marks_and_stays_in_its_folder(project):
    (project / FINAL).unlink()
    done = docs.build(project, draft=True)
    assert "Not measured yet [NM:demo]" in docs.CHECK.document_text(done["report"])
    assert done["report"].parent == project / "docs/generated/draft" and not (project / docs.REPORT).exists()


@pytest.mark.parametrize(
    "source", ["results/smoke/summary.json", "notes.json", "../results/final/distillation.json"]
)
def test_wrong_source_is_refused(project, source):
    put(project, "docs/report/not_measured.json", [{"id": "demo", "key": "demo", "source": source}])
    with pytest.raises(docs.BuildError, match="not an accepted source"):
        docs.build(project)


def test_summary_that_is_not_final_is_refused(project):
    put(project, FINAL, {**summary(), "kind": "smoke"})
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
    (project / "docs/report/09_discussion.md").unlink()
    with pytest.raises(docs.BuildError, match="missing section: docs/report/09_discussion.md"):
        docs.build(project)


def test_reference_that_is_never_cited_is_refused_and_the_order_follows_the_text(project):
    second = {**PAPER, "id": "2402.17753", "title": "U"}
    put(project, "docs/report/references.json", [PAPER, second])
    with pytest.raises(docs.BuildError, match="never cited: 2402.17753"):
        docs.build(project)
    put(project, "docs/report/00_abstract.md", "# Abstract\n\nWords [2402.17753].\n")
    docs.build(project)
    assert "Words [1]." in text_of(project) and "It is 0.123 [2]." in text_of(project)


def test_tables_figures_and_headings(project):
    text = "# Results\n\n## Quality\n\n| A | B |\n|---|---|\n| **x** | y |\n\n"
    text += "<!-- caption: Four models -->\n<!-- table: quality -->\n<!-- figure: test -->\n"
    put(project, "docs/report/08_results.md", text)
    docs.build(project)
    made = {
        str(path.relative_to(project / "docs/generated")) for path in files_of(project / "docs/generated")
    }
    assert made == {"numbers.json", "figures/test.png"}
    document = Document(project / docs.REPORT)
    plain, models = document.tables[1:3]
    assert [[c.text for c in row.cells] for row in plain.rows] == [["A", "B"], ["x", "y"]]
    assert [c.text for c in models.rows[1].cells] == [parts.TEACHER, "0.720", "0.720", "0.720", "0.720"]
    assert [c.text for c in models.rows[2].cells][-1] == "0.710 \u00b1 0.010"
    assert len(models.rows) == 5 and len(document.inline_shapes) == 1
    assert "Table 1. Quality" in text_of(project) and "Table 2. Four models" in text_of(project)
    assert "Figure 1. PR-AUC on the two test" in text_of(project)
    heads = [p for p in document.paragraphs if p.style.name == "Heading 2"]
    assert [p.text for p in heads] == ["Quality"] and heads[0]._p.pPr.numPr.ilvl.val == 1


def test_screenshots_in_the_report_and_in_markdown(project):
    row = "| Not measured yet [NM:demo] |\n| Not captured yet [NM:readme-shot-vault] |\n"
    put(project, "README.md", row)
    put(project, "docs/report/07_implementation.md", "# I\n\n<!-- screenshot: vault | The vault. -->\n")
    with pytest.raises(docs.BuildError, match="docs/screenshots/vault.png does not exist"):
        docs.build(project)
    (project / "docs/screenshots").mkdir()
    Image.new("RGB", (40, 30)).save(project / "docs/screenshots/vault.png")
    docs.build(project)
    text = (project / "README.md").read_text()
    assert "<!--NM:demo-->0.123<!--/NM-->" in text
    assert "| ![Vault page of the dashboard](docs/screenshots/vault.png) |" in text
    assert "Figure 1. The vault." in text_of(project)
    assert len(Document(project / docs.REPORT).inline_shapes) == 1
    docs.build(project)  # nothing is open any more, so the text stays the same
    assert (project / "README.md").read_text() == text


@pytest.mark.parametrize("name", sorted(parts.TABLES))
def test_every_table_is_complete_or_names_the_missing_file(tmp_path, name):
    made_up.write(tmp_path)
    numbers = parts.Numbers(tmp_path, True)
    rows = parts.TABLES[name](numbers)
    assert not numbers.missing and len({len(row) for row in rows}) == 1
    empty = parts.Numbers(tmp_path / "empty", True)
    parts.TABLES[name](empty)
    assert empty.missing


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
        assert parts.accepted(item["source"]), name
        assert len({"key", "parts", "sentence"} & item.keys()) == 1, name
        assert item.get("sentence", "runs") in parts.SENTENCES, name
