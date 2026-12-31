"""Wrong references must be found, whichever official record is used."""

import json

import pytest
import verify_all
from verify_all import Failed

PAPER = {
    "title": "A Paper: Part 1",
    "year": 2024,
    "authors": ["A. Known"],
    "link": "https://arxiv.org/abs/2401.00001",
}
RECORD = {"2401.00001": ("A paper - part 1", "2024", ["Ann Known", "Bo Other"])}


def offline(ids):
    raise OSError("429")


@pytest.fixture
def references(tmp_path, monkeypatch):
    monkeypatch.setattr(verify_all, "ROOT", tmp_path)
    monkeypatch.setattr(verify_all, "documents", lambda: {"report": "see 2401.00001"})
    monkeypatch.setattr(verify_all, "arxiv_records", offline)
    monkeypatch.setattr(verify_all, "datacite_records", lambda ids: RECORD)
    (tmp_path / "docs/report").mkdir(parents=True)

    def save(**changes):
        (tmp_path / "docs/report/references.json").write_text(json.dumps([PAPER | changes]))

    save()
    return save


def test_the_second_source_is_used_and_named(references):
    assert "DataCite" in verify_all.check_references()


@pytest.mark.parametrize(
    "change", [{"title": "A Paper: Part 2"}, {"year": 2023}, {"authors": ["C. Invented"]}]
)
def test_a_wrong_reference_is_found(references, change):
    references(**change)
    with pytest.raises(Failed, match="differs"):
        verify_all.check_references()


def test_unknown_papers_and_no_connection_fail(references, monkeypatch):
    monkeypatch.setattr(verify_all, "documents", lambda: {"report": "see 2402.99999"})
    with pytest.raises(Failed, match="not in references.json"):
        verify_all.check_references()
    monkeypatch.setattr(verify_all, "datacite_records", lambda ids: {})
    with pytest.raises(Failed, match="no record"):
        verify_all.check_references()
    monkeypatch.setattr(verify_all, "datacite_records", offline)
    with pytest.raises(Failed, match="neither arXiv nor DataCite"):
        verify_all.check_references()
