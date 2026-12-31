"""The paper and the slides. Values here are made up; nothing is written into the project.

LaTeX is not installed, so these tests do not show that the paper compiles (gap G4).
"""

import json
import re
import sys
import zlib
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs"))
import doc_parts  # noqa: E402
import paper_tex  # noqa: E402
import slides_pptx  # noqa: E402

REFERENCES = json.loads((ROOT / "docs/report/references.json").read_text(encoding="utf-8"))
GOOD = r"""\documentclass{IEEEtran}
\begin{document}
Text~\cite{a} costs 5\% and Table~\ref{tab:x} shows $a_1 + b$.
\begin{table}\caption{C}\label{tab:x}\begin{tabular}{ll}
A \& B & C \\
\end{tabular}\end{table}
\begin{thebibliography}{9}\bibitem{a} Name.\end{thebibliography}
\end{document}
"""


class MadeUp(doc_parts.Numbers):
    """A value for every path, so that the finished layout can be checked."""

    def value(self, source, key):
        if key.endswith("parameters"):
            return 184_000_000
        return zlib.crc32(key.encode()) % 1000 / 1000 * (7e8 if "bytes" in key else 1)


class Nothing(doc_parts.Numbers):
    def value(self, source, key):
        return None


def paper(tmp_path, kind=MadeUp):
    numbers = kind(ROOT, True)
    numbers.file = doc_parts.PAPER
    text, missing = paper_tex.make(ROOT, numbers, REFERENCES, tmp_path / "figures", "figures")
    return text, missing, numbers


def slides(tmp_path, kind=MadeUp):
    numbers = kind(ROOT, True)
    numbers.file = doc_parts.SLIDES
    deck, missing = slides_pptx.make(ROOT, numbers, tmp_path / "figures")
    return deck, missing, numbers


def test_real_paper_has_no_mistake_that_can_be_found_without_latex(tmp_path):
    for kind in (MadeUp, Nothing):
        text, _, _ = paper(tmp_path, kind)
        assert paper_tex.problems(text, tmp_path) == []


def test_paper_marks_every_missing_value(tmp_path):
    text, _, numbers = paper(tmp_path, Nothing)
    assert doc_parts.OPEN in text and any("poison/seen/recall" in m for m in numbers.missing)
    text, missing, numbers = paper(tmp_path)
    assert not numbers.missing and text.count(doc_parts.OPEN) == len(missing)  # only unwritten sections


def test_paper_lists_only_cited_papers_in_order(tmp_path):
    items = [
        {"id": k, "authors": ["A B"] * n, "title": "T & U", "year": 2024} for k, n in (("x", 7), ("y", 2))
    ]
    text = paper_tex.references(items, r"\cite{y} \cite{x, y}")
    assert text.index(r"\bibitem{y}") < text.index(r"\bibitem{x}")
    assert "A B et al., ``T \\& U,''" in text and "A B and A B," in text
    with pytest.raises(doc_parts.BuildError, match="z is cited"):
        paper_tex.references(items, r"\cite{z}")


def test_correct_latex_is_accepted(tmp_path):
    assert paper_tex.problems(GOOD, tmp_path) == []


@pytest.mark.parametrize(
    "old, new, message",
    [
        (r"\end{table}", "", "not match"),
        ("Name.", "Name.}", "closing brace"),
        ("Text", "{Text", "braces are not closed"),
        (r"\cite{a}", r"\cite{b}", "without a reference: b"),
        (r"\cite{a}", "", "never cited: a"),
        (r"\ref{tab:x}", r"\ref{tab:y}", "without a label: tab:y"),
        (r"\ref{tab:x}", "", "never mentioned: tab:x"),
        (r"5\%", "5%", "unescaped %"),
        ("Text", "A_B", "unescaped _"),
        ("Text", "A & B", "unescaped &"),
        ("Text", "A # B", "unescaped #"),
        ("+ b$", "+ b", "not closed"),
        ("Text", "Caf\u00e9", "not ASCII"),
        ("Text", '"Text"', "quotation"),
        ("Text", r"\textbff{T}", "unknown command"),
        ("Text", r"A\\ [B]", "line break"),
        (r"& C \\", r"& C & D \\", "3 cells instead of 2"),
        ("Text", r"\includegraphics{no.png}", "does not exist: no.png"),
        ("A \\&", "wide " * 60 + "\\&", "pt wide"),
        ("Name.", r"Name.\label{tab:x}", "label used twice"),
    ],
)
def test_each_latex_mistake_is_found(tmp_path, old, new, message):
    assert old in GOOD
    found = paper_tex.problems(GOOD.replace(old, new, 1), tmp_path)
    assert any(message in line for line in found), found


def test_slides_fit_and_have_notes(tmp_path):
    for kind in (MadeUp, Nothing):
        deck, _, _ = slides(tmp_path, kind)
        assert slides_pptx.problems(deck) == []
        assert 12 <= len(deck.slides) <= 15
        notes = [s.notes_slide.notes_text_frame.text for s in deck.slides]
        assert all(len(text.split()) >= 40 for text in notes)
        assert all("\n" not in text for text in notes)


def test_slides_report_missing_values_and_answers(tmp_path):
    _, missing, numbers = slides(tmp_path, Nothing)
    assert any("figure attacks_slide" in m for m in numbers.missing)
    if not (ROOT / slides_pptx.FINDINGS).exists():
        assert sum("has no answer for" in m for m in missing) == 4


def test_red_is_used_only_for_threats(tmp_path):
    deck, _, _ = slides(tmp_path)
    red = set()
    for slide in deck.slides:
        for shape in slide.shapes:
            if shape.name == "card" and str(shape.line.color.rgb) == slides_pptx.RED:
                red.add(slide.shapes.title.text_frame.text)
    assert red == {
        "One planted message can change a later answer",
        "The gate checks every message before it is stored",
    }


@pytest.mark.parametrize(
    "box, words, message",
    [
        ((1, 1, 2, 0.3), "many words " * 20, "text needs"),
        ((1, 1, 0.5, 3), "Extraordinarily", "wider than its box"),
        ((12, 1, 3, 1), "Out", "leaves the slide"),
        ((1, 7, 3, 1), "Low", "at the bottom"),
        ((3, 3.2, 3, 1), "Over", "overlap"),
    ],
)
def test_layout_mistakes_are_found(box, words, message):
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    for place, text in (((4, 3, 3, 1), "Fine"), (box, words)):
        frame = slide.shapes.add_textbox(*map(Inches, place)).text_frame
        frame.word_wrap = True
        frame.text = text
        frame.paragraphs[0].runs[0].font.size = Pt(18)
    assert any(message in line for line in slides_pptx.problems(deck))


def test_authors_are_written_in_one_ieee_style():
    assert doc_parts.ieee_authors(["A. B", "C. D"]) == "A. B and C. D"
    assert doc_parts.ieee_authors(["A. B", "C. D", "E. F"]) == "A. B, C. D, and E. F"
    assert doc_parts.ieee_authors(["A. B"] * 7) == "A. B et al."
    initials = re.compile(r"((\w\.-?)+ )+\w[\w' -]+")
    teams = {"Qwen"}
    for item in REFERENCES:
        for name in item["authors"]:
            assert name in teams or initials.fullmatch(name), f"{item['id']}: {name}"
