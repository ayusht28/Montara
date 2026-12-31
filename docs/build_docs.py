#!/usr/bin/env python3
"""Build docs/report.docx, docs/paper.tex and docs/slides.pptx, and fill the Markdown deliverables.

    python docs/build_docs.py            final build; stops if any value or section is missing
    python docs/build_docs.py --draft    keeps the open marks and writes to docs/generated/draft/

Text comes from docs/report/*.md. An open number is written as `Not measured yet [NM:<id>]`, and
docs/report/not_measured.json gives the file and key behind each id, or the name of a sentence that
doc_parts.py chooses from the results. A filled value in a Markdown deliverable stays between two hidden
comments, so the build can be run again.
`Not captured yet [NM:<name>-shot-<page>]` becomes the image docs/screenshots/<page>.png once it exists.
Result tables and figures are made only from result files: `<!-- table: name -->` and
`<!-- figure: name -->`. `<!-- screenshot: name | caption -->` shows docs/screenshots/<name>.png.
References are numbered in the order of their first citation. The paper comes from docs/paper/
(paper_tex.py) and the slides from slides_pptx.py.
Every number that is written is listed in docs/generated/numbers.json.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paper_tex  # noqa: E402
import slides_pptx  # noqa: E402
from doc_parts import (  # noqa: E402
    CHECK,
    FIGURES,
    HOME,
    MARKDOWN,
    OPEN,
    PAPER,
    REPORT,
    SECTIONS,
    SLIDES,
    TABLES,
    BuildError,
    Numbers,
    ieee_authors,
)  # fmt: skip


# ---- Word document ------------------------------------------------------------------------------
def field(paragraph, code: str, shown: str = "", dirty: bool = False) -> None:
    """A Word field with a stored result."""

    def char(kind: str) -> None:
        element = OxmlElement("w:fldChar")
        element.set(qn("w:fldCharType"), kind)
        if dirty and kind == "begin":
            element.set(qn("w:dirty"), "true")
        paragraph.add_run()._r.append(element)

    char("begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = f" {code} "
    paragraph.add_run()._r.append(instruction)
    char("separate")
    paragraph.add_run(shown)
    char("end")


CITED = re.compile(r"\[(\d{4}\.\d{5})\]")
INLINE = re.compile(r"\*\*(.+?)\*\*|`([^`]+)`|\*([^*\s][^*]*)\*|\[([^\]]+)\]\((https?://[^)\s]+)\)")


class Report:
    def __init__(self, numbers: Numbers, references: list[dict], work: Path):
        self.numbers, self.work = numbers, work
        self.order = {item["id"]: i for i, item in enumerate(references, 1)}
        self.references = references
        self.doc = Document()
        self.count = {"Table": 0, "Figure": 0}
        self.heading_text, self.tables_here = "", 0
        self.outline: str | None = None
        self.contents: list[tuple[int, str]] = []
        self._styles()

    def _styles(self) -> None:
        styles = self.doc.styles
        styles["Normal"].font.name, styles["Normal"].font.size = "Calibri", Pt(11)
        styles["Normal"].paragraph_format.space_after = Pt(6)
        for n in (1, 2, 3):
            styles[f"Heading {n}"].font.color.rgb = RGBColor(0x19, 0x19, 0x19)
            styles[f"Heading {n}"].paragraph_format.keep_with_next = True
        styles["Caption"].font.color.rgb = RGBColor(0x44, 0x44, 0x44)
        section = self.doc.sections[0]
        section.page_width, section.page_height = Inches(8.27), Inches(11.69)
        section.different_first_page_header_footer = True
        foot = section.footer.paragraphs[0]
        foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
        field(foot, "PAGE", "1")

    def _number(self, paragraph, level: int) -> None:
        """Real Word heading numbers (1, 1.1, 1.1.1), so they follow every later edit."""
        root = self.doc.part.numbering_part.element
        if self.outline is None:
            self.outline = str(max([int(n.get(qn("w:numId"))) for n in root.findall(qn("w:num"))] + [0]) + 1)
            abstract = OxmlElement("w:abstractNum")
            abstract.set(qn("w:abstractNumId"), "900")
            kind = OxmlElement("w:multiLevelType")
            kind.set(qn("w:val"), "multilevel")
            abstract.append(kind)
            for i in range(3):
                item = OxmlElement("w:lvl")
                item.set(qn("w:ilvl"), str(i))
                pattern = ".".join(f"%{n + 1}" for n in range(i + 1))
                for tag, value in (
                    ("start", "1"),
                    ("numFmt", "decimal"),
                    ("suff", "space"),
                    ("lvlText", pattern),
                ):
                    part = OxmlElement(f"w:{tag}")
                    part.set(qn("w:val"), value)
                    item.append(part)
                abstract.append(item)
            first = root.find(qn("w:num"))  # Word needs every abstractNum before the first num
            root.append(abstract) if first is None else first.addprevious(abstract)
            number = OxmlElement("w:num")
            number.set(qn("w:numId"), self.outline)
            link = OxmlElement("w:abstractNumId")
            link.set(qn("w:val"), "900")
            number.append(link)
            root.append(number)
        chosen = paragraph._p.get_or_add_pPr().get_or_add_numPr()
        chosen.get_or_add_ilvl().val = level - 1
        chosen.get_or_add_numId().val = int(self.outline)

    def inline(self, paragraph, text: str) -> None:
        text = CITED.sub(self._cite, text)
        at = 0
        for match in INLINE.finditer(text):
            paragraph.add_run(text[at : match.start()])
            bold, code, italic, label, link = match.groups()
            run = paragraph.add_run(bold or code or italic or f"{label} ({link})")
            run.bold, run.italic = bool(bold) or None, bool(italic) or None
            if code:
                run.font.name, run.font.size = "Consolas", Pt(9.5)
            at = match.end()
        paragraph.add_run(text[at:])

    def _cite(self, match: re.Match) -> str:
        if match[1] not in self.order:
            raise BuildError(f"{match[1]} is cited but is not in references.json")
        return f"[{self.order[match[1]]}]"

    def heading(self, text: str, level: int, numbered: bool = True) -> None:
        text = re.sub(r"^\d+\.\s+", "", text)
        paragraph = self.doc.add_heading(text, level)
        paragraph.paragraph_format.page_break_before = level == 1
        if numbered:
            self._number(paragraph, level)
        self.contents.append((level, text))
        self.heading_text, self.tables_here = text, 0

    def caption(self, kind: str, text: str) -> None:
        self.count[kind] += 1
        paragraph = self.doc.add_paragraph(style="Caption")
        paragraph.add_run(f"{kind} ")
        field(paragraph, f"SEQ {kind} \\* ARABIC", str(self.count[kind]))
        paragraph.add_run(f". {text}")
        paragraph.paragraph_format.keep_with_next = kind == "Table"

    def table(self, rows: list[list[str]], caption: str = "") -> None:
        width = len(rows[0])
        if any(len(row) != width for row in rows):
            raise BuildError(f"a table under '{self.heading_text}' has rows of different length")
        self.tables_here += 1
        extra = f" ({rows[0][0].lower()})" if self.tables_here > 1 else ""
        self.caption("Table", caption or self.heading_text + extra)
        table = self.doc.add_table(len(rows), width, style="Table Grid")
        for r, row in enumerate(rows):
            for c, text in enumerate(row):
                paragraph = table.cell(r, c).paragraphs[0]
                paragraph.paragraph_format.space_after = Pt(0)
                self.inline(paragraph, text)
                for run in paragraph.runs:
                    run.font.size = Pt(9)
                    run.bold = True if r == 0 else run.bold
        properties = table.rows[0]._tr.get_or_add_trPr()
        properties.append(OxmlElement("w:tblHeader"))  # the header row repeats on every page
        for row in table.rows:
            row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    def figure(self, name: str) -> None:
        if name not in FIGURES:
            raise BuildError(f"unknown figure: {name}")
        make, caption = FIGURES[name]
        path = self.work / f"{name}.png"
        if make(self.numbers, path):
            shape = self.doc.add_picture(str(path), width=Inches(6.2))
            shape._inline.docPr.set("descr", caption)
            self.doc.paragraphs[-1].paragraph_format.keep_with_next = True
        else:
            self.doc.add_paragraph(f"{OPEN} (figure: {name})")
        self.caption("Figure", caption)

    def screenshot(self, name: str, caption: str) -> None:
        path = self.numbers.root / f"docs/screenshots/{name}.png"
        if path.exists():
            self.doc.add_picture(str(path), width=Inches(6.2))._inline.docPr.set("descr", caption)
            self.doc.paragraphs[-1].paragraph_format.keep_with_next = True
        else:
            self.numbers.missing.append(f"{REPORT}: docs/screenshots/{name}.png does not exist")
            self.doc.add_paragraph(f"Not captured yet (screenshot: {name})")
        self.caption("Figure", caption)

    def markdown(self, text: str, numbered: bool = True) -> None:
        lines, i, caption = text.splitlines(), 0, ""
        special = re.compile(r"#{1,3} |\||[-*] |\d+\. |    |<!--|```")
        while i < len(lines):
            line = lines[i]
            if not line.strip():
                i += 1
            elif match := re.match(r"(#{1,3}) (.+)", line):
                self.heading(match[2].strip(), len(match[1]), numbered)
                i += 1
            elif match := re.fullmatch(r"<!-- (table|figure|caption|screenshot): (.+?) -->", line.strip()):
                kind, value = match.groups()
                if kind == "caption":
                    caption = value
                elif kind == "figure":
                    self.figure(value)
                elif kind == "screenshot":
                    self.screenshot(*value.split(" | "))
                elif value not in TABLES:
                    raise BuildError(f"unknown table: {value}")
                else:
                    self.table(TABLES[value](self.numbers), caption)
                    caption = ""
                i += 1
            elif line.startswith("|"):
                rows = []
                while i < len(lines) and lines[i].startswith("|"):
                    rows.append([cell.strip() for cell in re.split(r"(?<!\\)\|", lines[i].strip())[1:-1]])
                    i += 1
                if len(rows) < 2 or not all(re.fullmatch(r":?-+:?", cell) for cell in rows[1]):
                    raise BuildError(f"a table under '{self.heading_text}' has no header line")
                self.table([rows[0], *rows[2:]], caption)
                caption = ""
            elif line.startswith("    ") or line.startswith("```"):
                fence, block = line.startswith("```"), []
                i += fence
                while i < len(lines) and (
                    not lines[i].startswith("```") if fence else lines[i].startswith("    ")
                ):
                    block.append(lines[i] if fence else lines[i][4:])
                    i += 1
                i += fence
                run = self.doc.add_paragraph().add_run("\n".join(block))
                run.font.name, run.font.size = "Consolas", Pt(9.5)
            elif match := re.match(r"([-*]|\d+\.) (.+)", line):
                item, i = [match[2]], i + 1
                while i < len(lines) and re.match(r"  +\S", lines[i]):
                    item.append(lines[i].strip())
                    i += 1
                if match[1] in "-*":
                    paragraph = self.doc.add_paragraph(style="List Bullet")
                else:  # the number is plain text, so every list keeps the numbers of its source
                    paragraph = self.doc.add_paragraph()
                    paragraph.paragraph_format.left_indent = Inches(0.3)
                    paragraph.paragraph_format.first_line_indent = Inches(-0.25)
                    paragraph.add_run(match[1] + " ")
                self.inline(paragraph, " ".join(item))
            elif line.startswith("<!--") or line.startswith("####"):
                raise BuildError(f"cannot convert this line: {line[:80]}")
            else:
                block = [line.strip()]
                i += 1
                while i < len(lines) and lines[i].strip() and not special.match(lines[i]):
                    block.append(lines[i].strip())
                    i += 1
                self.inline(self.doc.add_paragraph(), " ".join(block))

    def title_page(self, text: str) -> None:
        blocks = [line for line in text.splitlines() if line.strip()]
        title = self.doc.add_paragraph(blocks[0].lstrip("# "), style="Title")
        title.paragraph_format.space_before = Pt(140)
        for line in blocks[1:]:
            if not line.startswith("|"):
                self.inline(self.doc.add_paragraph(), line)
        rows = [[c.strip() for c in line.split("|")[1:-1]] for line in blocks if line.startswith("|")][2:]
        table = self.doc.add_table(len(rows), 2)
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                table.cell(r, c).text = value

    def contents_page(self) -> object:
        paragraph = self.doc.add_paragraph()
        paragraph.add_run().add_break(WD_BREAK.PAGE)
        run = paragraph.add_run("Contents")
        run.bold, run.font.size = True, Pt(16)
        return self.doc.add_paragraph()

    def fill_contents(self, paragraph) -> None:
        shown = "\n".join("    " * (level - 1) + text for level, text in self.contents if level < 3)
        field(paragraph, 'TOC \\o "1-2" \\h \\z \\u', shown, dirty=True)

    def reference_list(self) -> None:
        self.heading("References", 1, numbered=False)
        for number, item in enumerate(self.references, 1):
            names = ieee_authors(item["authors"])
            self.doc.add_paragraph(
                f"[{number}] {names}, “{item['title']},” arXiv:{item['id']}, {item['year']}. "
                f"[Online]. Available: {item['link']}"
            )


# ---- build --------------------------------------------------------------------------------------
def unexplained(name: str, text: str, numbers: Numbers, allowed: dict) -> list[str]:
    """Decimals and percentages that have no listed source, by the rule of the final check."""
    known = {
        n.replace(" ", "")
        for e in numbers.entries
        if e["file"] == name
        for n in CHECK.NUMBER.findall(e["text"])
    }
    text = text.replace(r"\%", "%")  # the paper is LaTeX
    text = re.sub(r"https?://\S+|arXiv:?\s?\d{4}\.\d{5}|\b\d{4}\.\d{5}\b", " ", text)
    found = {n.replace(" ", "").replace("\u00a0", "") for n in CHECK.NUMBER.findall(text)}
    return sorted(found - known - set(allowed.get(name, {})))


def in_order(references: list[dict], text: str) -> tuple[list[dict], list[str]]:
    """The cited references in the order of their first citation, and the ids of the others."""
    known = {item["id"]: item for item in references}
    cited = [key for key in dict.fromkeys(CITED.findall(text)) if key in known]
    return [known[key] for key in cited], [key for key in known if key not in cited]


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build(root: Path, draft: bool = False) -> dict:
    """Make every document in a work folder, and put them in place only when all checks have passed."""
    if draft:
        return _build(root, root / "docs/generated/draft", True)
    generated = root / "docs/generated"
    generated.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".build-", dir=generated) as work:
        return _build(root, Path(work), False)


def _build(root: Path, out: Path, draft: bool) -> dict:
    docs = root / "docs"
    link = "figures" if draft else "generated/figures"  # as seen from the paper
    numbers, problems = Numbers(root, draft), []
    references = json.loads((docs / "report/references.json").read_text(encoding="utf-8"))
    paths = {name: docs / f"report/{name}.md" for name in SECTIONS}
    texts = {name: path.read_text(encoding="utf-8") for name, path in paths.items() if path.exists()}
    ordered, uncited = in_order(references, "\n".join(texts.values()))
    problems += [f"{REPORT}: reference that is never cited: {key}" for key in uncited]
    report = Report(numbers, ordered, out / link)
    report.title_page((docs / "report/00_front_matter.md").read_text(encoding="utf-8"))
    contents = report.contents_page()
    for name in SECTIONS:
        if name in texts:
            text = numbers.fill(texts[name], REPORT, keep_id=False)
            report.markdown(text, numbered=name != "00_abstract")
        else:
            problems.append(f"missing section: docs/report/{name}.md")
    report.reference_list()
    report.fill_contents(contents)

    figures = report.work
    numbers.file = PAPER
    paper, missing = paper_tex.make(root, numbers, references, figures, link)
    problems += missing + [f"{PAPER}: {p}" for p in paper_tex.problems(paper, out)]
    numbers.file = SLIDES
    slides, missing = slides_pptx.make(root, numbers, figures)
    problems += missing + [f"{SLIDES}: {p}" for p in slides_pptx.problems(slides)]

    pages = {}
    for name in MARKDOWN:
        if (root / name).exists():
            before = (root / name).read_text(encoding="utf-8")
            after = numbers.screenshots(numbers.fill(before, name, keep_id=True), name)
            pages[name] = (before, after)

    path = docs / "generated/allowed_numbers.json"
    allowed = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    report_file, slides_file = out / "report.docx", out / "slides.pptx"
    out.mkdir(parents=True, exist_ok=True)
    properties = report.doc.core_properties
    properties.title, properties.comments = "SmritiKavach", ""
    properties.author = properties.last_modified_by = "[[STUDENT NAME]]"
    report.doc.save(report_file)
    slides.save(slides_file)
    texts = {REPORT: CHECK.document_text(report_file), SLIDES: CHECK.document_text(slides_file), PAPER: paper}
    texts |= {name: after for name, (_, after) in pages.items()}
    for name, text in texts.items():
        for number in unexplained(name, text, numbers, allowed):
            problems.append(f"{name}: {number} has no source in allowed_numbers.json")
        if not draft and (left := CHECK.LEFTOVER.search(text)):
            problems.append(f"{name}: unfinished text: {left[0]}")
    problems = list(dict.fromkeys(numbers.missing + problems))
    if draft:
        for name, (_, after) in pages.items():
            write_text(out / Path(name).name, after)
        write_text(out / "paper.tex", paper)
        write_text(out / "numbers.json", json.dumps(numbers.entries, indent=2) + "\n")
        return {"problems": problems, "numbers": len(numbers.entries), "report": report_file}
    if problems:
        raise BuildError("not built:\n  " + "\n  ".join(problems))
    path = docs / "generated/numbers.json"
    report_file.replace(root / REPORT)
    slides_file.replace(root / SLIDES)
    write_text(root / PAPER, paper)
    (docs / link).mkdir(parents=True, exist_ok=True)
    for figure in figures.glob("*"):
        figure.replace(docs / link / figure.name)
    for name, (before, after) in pages.items():
        if after != before:
            write_text(root / name, after)
    write_text(path, json.dumps(numbers.entries, indent=2) + "\n")
    return {"problems": [], "numbers": len(numbers.entries), "report": root / REPORT}


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--draft", action="store_true")
    args = parser.parse_args()
    try:
        done = build(HOME, args.draft)
    except BuildError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"wrote {done['report'].relative_to(HOME)} with {done['numbers']} measured numbers")
    if done["problems"]:
        print(f"still open: {len(done['problems'])}")
        for problem in done["problems"]:
            print(" ", problem)
    return 0


if __name__ == "__main__":
    sys.exit(main())
