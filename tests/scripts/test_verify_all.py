"""verify_all.py decides if the project passes, so each test plants a fault that it must catch."""

import json
import sys
import zipfile

import pytest
import verify_all
from verify_all import Failed


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setattr(verify_all, "ROOT", tmp_path)
    monkeypatch.setattr(verify_all, "DELIVERABLES", ("docs/a.md",))
    for folder in ("docs/generated", "results/final", "reviews", "dashboard/src"):
        (tmp_path / folder).mkdir(parents=True)
    (tmp_path / "GAPS.md").write_text("- **G1. Templates.** Text.\n- **G2. Browser.** Text.\n")
    write(tmp_path, "results/final/distillation.json", {"kind": "final", "a": {"recall": {"mean": 0.8123}}})
    write(tmp_path, "docs/generated/numbers.json", [entry()])
    write(tmp_path, "docs/generated/allowed_numbers.json", {"docs/a.md": {"0.95": "configs/base.yaml"}})
    (tmp_path / "docs/a.md").write_text("Recall was 81.2%. The limit is 0.95. See arXiv 2608.21230.")
    return tmp_path


def write(root, name, content):
    (root / name).write_text(json.dumps(content))


def entry(**changes):
    base = {"file": "docs/a.md", "key": "a/recall/mean", "format": ".1f", "scale": 100, "suffix": "%"}
    return {**base, "text": "81.2%", **changes}


def test_matching_numbers_pass(project):
    assert "1 numbers" in verify_all.check_numbers()


def test_number_that_differs_from_results_fails(project):
    write(project, "results/final/distillation.json", {"kind": "final", "a": {"recall": {"mean": 0.7}}})
    with pytest.raises(Failed, match="should be 70.0%"):
        verify_all.check_numbers()


def test_number_from_another_accepted_source(project):
    (project / "configs").mkdir()
    write(project, "configs/engine.json", {"tau_days": 81.2})
    good = entry(source="configs/engine.json", key="tau_days", scale=1)
    write(project, "docs/generated/numbers.json", [good])
    assert verify_all.check_numbers()
    write(project, "docs/generated/numbers.json", [{**good, "source": "docs/generated/allowed_numbers.json"}])
    with pytest.raises(Failed, match="not an accepted source"):
        verify_all.check_numbers()


def test_unexplained_number_fails(project):
    (project / "docs/a.md").write_text("Recall was 81.2%, and precision was 93.4%.")
    with pytest.raises(Failed, match="93.4%"):
        verify_all.check_numbers()


def test_number_missing_from_document_fails(project):
    (project / "docs/a.md").write_text("Recall was good.")
    with pytest.raises(Failed, match="does not contain"):
        verify_all.check_numbers()


def test_missing_result_fails(project):
    write(project, "docs/generated/numbers.json", [entry(key="a/precision/mean")])
    with pytest.raises(Failed, match="no value"):
        verify_all.check_numbers()


@pytest.mark.parametrize("name", ["results/final/distillation.json", "docs/a.md"])
def test_smoke_results_fail(project, name):
    text = json.dumps({"kind": "smoke"}) if name.endswith("json") else "From results/smoke/x.json"
    (project / name).write_text(text)
    with pytest.raises(Failed):
        verify_all.check_no_smoke()


@pytest.mark.parametrize("text", ["TODO", "Not measured yet [NM:x]", "a placeholder", "{{value}}", "TBD"])
def test_leftover_text_is_found(text):
    assert verify_all.LEFTOVER.search(verify_all.COLLEGE_FIELD.sub("", f"Some words {text} here"))


def test_college_fields_are_allowed():
    text = "[[COLLEGE]] [[GUIDE]] [[ROLL NUMBER]]"
    assert not verify_all.LEFTOVER.search(verify_all.COLLEGE_FIELD.sub("", text))


def run_with(monkeypatch, check, *arguments):
    monkeypatch.setattr(verify_all, "CHECKS", (("first", check),))
    monkeypatch.setattr(sys, "argv", ["verify_all.py", *arguments])
    return verify_all.main()


def crash():
    raise RuntimeError("unexpected")


def test_exit_code_zero_only_when_all_pass(project, monkeypatch, capsys):
    assert run_with(monkeypatch, lambda: "fine") == 0
    assert run_with(monkeypatch, crash) == 1
    assert "FAIL first: RuntimeError: unexpected" in capsys.readouterr().out


def test_partial_run_never_counts(project, monkeypatch):
    assert run_with(monkeypatch, lambda: "fine", "--only", "1") == 1


@pytest.mark.parametrize(
    ("line", "accepted"),
    [
        ("AGREED GAP: G2 for check 1", True),
        ("AGREED GAP: G2 for check 2", False),
        ("AGREED GAP: G9 for check 1", False),
        ("I do not write AGREED GAP: G2 for check 1", False),
    ],
)
def test_gap_needs_written_agreement_and_a_known_gap(project, monkeypatch, line, accepted):
    (project / "reviews/final.md").write_text(line + "\n")
    assert (run_with(monkeypatch, crash) == 0) is accepted


def test_gaps_must_be_after_the_limitations_heading(project, monkeypatch):
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

    def report(*lines):
        body = "".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in lines)
        with zipfile.ZipFile(project / "docs/report.docx", "w") as archive:
            archive.writestr("word/document.xml", f'<w:document xmlns:w="{w}">{body}</w:document>')

    report("Intro", "Limitations", "G1 templates and G2 browser")
    assert "2 gaps" in verify_all.check_gaps()
    report("G2 is only mentioned early", "Limitations", "G1 templates")
    with pytest.raises(Failed, match="G2"):
        verify_all.check_gaps()


def test_names_with_a_slash_are_found_and_wrong_paths_are_not():
    results = {"models": {"teacher/seed0": {"f1": 0.5}}, "list": [1, 2]}
    assert verify_all.dig(results, "models/teacher/seed0/f1") == 0.5
    assert verify_all.dig(results, "list/1") == 2
    for wrong in ("models/teacher/f1", "models/teacher/seed0/f2", "list/2", "models/seed0/f1"):
        with pytest.raises(Failed, match="no value"):
            verify_all.dig(results, wrong)
