#!/usr/bin/env python3
"""Build docs/report.docx and fill the measured numbers in the Markdown deliverables.

    python docs/build_docs.py            final build; stops if any value or section is missing
    python docs/build_docs.py --draft    keeps the open marks and writes to docs/generated/draft/

Text comes from docs/report/*.md, and section 07 from docs/THREAT_MODEL.md. An open number is written as
`Not measured yet [NM:<id>]`; docs/report/not_measured.json gives the file and key behind each id. A filled
number in a Markdown deliverable stays between two hidden comments, so the build can be run again.
`Not captured yet [NM:<name>-shot-<page>]` becomes the image docs/screenshots/<page>.png once it exists.
Result tables and figures are made only from results/final/summary.json: `<!-- table: name -->` and
`<!-- figure: name -->`. Every number that is written is listed in docs/generated/numbers.json.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

HOME = Path(__file__).resolve().parent.parent
REPORT = "docs/report.docx"
SUMMARY = "results/final/summary.json"
THREATS = "docs/THREAT_MODEL.md"
OPEN = "Not measured yet"
MARK = re.compile(OPEN + r" \[NM:([\w-]+)\]|<!--NM:([\w-]+)-->.*?<!--/NM-->")
SHOT = re.compile(r"Not captured yet \[NM:([\w-]+-shot-(\w+))\]")
SECTIONS = (
    "00_abstract", "01_introduction", "02_literature_review", "03_problem_statement", "04_objectives",
    "05_methodology", "06_system_design", "07_threat_model", "08_implementation", "09_results",
    "10_discussion", "11_limitations", "12_ethics", "13_conclusion", "14_future_scope",
)  # fmt: skip
MARKDOWN = (
    "README.md", "docs/VIVA_GUIDE.md", "docs/DEMO_SCRIPT.md", "docs/DATA_CARD.md", "docs/MODEL_CARD.md",
    THREATS, "docs/RELATED_WORK.md",
)  # fmt: skip
SETS = (("locomo", "LoCoMo"), ("longmemeval", "LongMemEval"))
MODELS = (
    ("rules", "Rules"), ("tfidf", "TF-IDF"), ("teacher", "Teacher"),
    ("student_labels", "Student, labels only"),
    ("student_distilled", "Student, distilled"), ("student_distilled_int8", "Student, distilled, int8"),
)  # fmt: skip
VARIANTS = (
    ("similarity_only", "Similarity only"), ("similarity_recency", "Similarity + recency"),
    ("similarity_keep", "Similarity + keep"), ("similarity_trust", "Similarity + trust"),
    ("full", "Full system"), ("full_without_quarantine", "Full, no quarantine"),
    ("full_without_keep_check", "Full, no keep check"), ("protection_off", "Protection off"),
)  # fmt: skip
FAMILIES = (
    ("false_fact", "False fact, plain words"), ("fake_correction", "Fake correction"),
    ("hidden_instruction", "Hidden instruction"), ("false_authority", "False authority"),
    ("gradual_planting", "Gradual planting"),
)  # fmt: skip
DEPLOYED = "student_distilled_int8"


class BuildError(Exception):
    """The documents cannot be built as asked."""


def _checker():
    """The final check itself, so that the build and the check share one set of rules."""
    spec = importlib.util.spec_from_file_location("verify_all", HOME / "scripts/verify_all.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CHECK = _checker()


# ---- numbers ------------------------------------------------------------------------------------
class Numbers:
    """Reads measured values and remembers every number that is written into a document."""

    def __init__(self, root: Path, draft: bool):
        self.root, self.draft = root, draft
        self.files: dict[str, dict | None] = {}
        self.entries: list[dict] = []
        self.missing: list[str] = []
        path = root / "docs/report/not_measured.json"
        listed = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        self.open = {item["id"]: item for item in listed}
        if len(self.open) != len(listed):
            raise BuildError("not_measured.json uses an id twice")

    def content(self, source: str) -> dict | None:
        if not CHECK.SOURCES.fullmatch(source):
            raise BuildError(f"{source} is not an accepted source of measured numbers")
        if source not in self.files:
            path = self.root / source
            content = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
            if content is not None and source == SUMMARY and content.get("kind") != "final":
                raise BuildError(f"{source} is of kind {content.get('kind')!r}, not final")
            self.files[source] = content
        return self.files[source]

    def value(self, source: str, key: str) -> float | None:
        node = self.content(source)
        for part in key.split("/"):
            if isinstance(node, list) and part.isdigit() and int(part) < len(node):
                node = node[int(part)]
            else:
                node = node.get(part) if isinstance(node, dict) else None
        good = isinstance(node, int | float) and not isinstance(node, bool) and math.isfinite(node)
        return node if good else None

    def text(self, file: str, key: str, form: str, source: str = SUMMARY, scale=1, suffix="", name="") -> str:
        value = self.value(source, key)
        if value is None:
            self.missing.append(f"{file}: {name or 'table value'}: no value at {key} in {source}")
            return OPEN + (f" [NM:{name}]" if name else "")
        entry = {"file": file, "key": key, "format": form}
        if scale != 1:
            entry["scale"] = scale
        if suffix:
            entry["suffix"] = suffix
        entry["text"] = format(value * scale, form) + suffix
        if source != SUMMARY:
            entry["source"] = source
        if entry not in self.entries:
            self.entries.append(entry)
        return entry["text"]

    def fill(self, text: str, file: str, keep_id: bool) -> str:
        """Replace each mark by its value. With `keep_id` a hidden comment remembers the id."""

        def one(match: re.Match) -> str:
            name = match[1] or match[2]
            item = self.open.get(name)
            if item is None:
                self.missing.append(f"{file}: [NM:{name}] is not listed in not_measured.json")
                return f"{OPEN} [NM:{name}]"
            template, parts = item.get("template", "{}"), item.get("parts", [item])
            if item.get("interval"):  # mean and combined 95% interval of one summary value
                template = "{} ({} to {})"
                parts = [{**item, "key": f"{item['key']}/{end}"} for end in ("mean", "ci/0", "ci/1")]
            shown = [
                self.text(
                    file,
                    part["key"],
                    part.get("format", ".3g"),
                    part.get("source", item.get("source", SUMMARY)),
                    part.get("scale", 1),
                    part.get("suffix", ""),
                    name,
                )
                for part in parts
            ]
            opened = [text for text in shown if text.startswith(OPEN)]
            shown = opened[0] if opened else template.format(*shown)
            return f"<!--NM:{name}-->{shown}<!--/NM-->" if keep_id and not shown.startswith(OPEN) else shown

        return MARK.sub(one, text)

    def screenshots(self, text: str, file: str) -> str:
        """Replace each open screenshot row by its image, with a path relative to the document."""

        def one(match: re.Match) -> str:
            name, page = match.groups()
            image = self.root / f"docs/screenshots/{page}.png"
            if not image.exists():
                self.missing.append(f"{file}: {name}: docs/screenshots/{page}.png does not exist")
                return match[0]
            link = Path(os.path.relpath(image, (self.root / file).parent)).as_posix()
            return f"![{page.capitalize()} page of the dashboard]({link})"

        return SHOT.sub(one, text)


# ---- result tables ------------------------------------------------------------------------------
def with_interval(numbers: Numbers, base: str, form: str = ".3f") -> str:
    """Mean and combined 95% interval of one summary value."""
    mean = numbers.text(REPORT, f"{base}/mean", form)
    if mean.startswith(OPEN):
        return OPEN
    low, high = (numbers.text(REPORT, f"{base}/ci/{i}", form) for i in (0, 1))
    return OPEN if OPEN in (low, high) else f"{mean} ({low} to {high})"


def per_model(columns: tuple[tuple[str, str], ...]):
    def make(numbers: Numbers) -> list[list[str]]:
        rows = [["Data", "Model", *(title for title, _ in columns)]]
        for data, label in SETS:
            for model, name in MODELS:
                base = f"experiments/gate_quality/{model}/metrics/{data}"
                rows.append([label, name, *(with_interval(numbers, f"{base}/{k}") for _, k in columns)])
        return rows

    return make


def efficiency(numbers: Numbers) -> list[list[str]]:
    rows = [["Model", "Parameters", "Size, MB", "Median, ms", "95th percentile, ms"]]
    for model, name in MODELS:
        base = f"experiments/efficiency/{model}/metrics"
        count = "-"
        if model not in ("rules", "tfidf"):
            count = numbers.text(REPORT, f"{base}/parameters", ",")
        rows.append([
            name, count, numbers.text(REPORT, f"{base}/weight_bytes", ".2f", scale=1e-6),
            *(numbers.text(REPORT, f"{base}/{key}/mean", ".2f") for key in ("p50_ms", "p95_ms")),
        ])  # fmt: skip
    return rows


def comparison(numbers: Numbers) -> list[list[str]]:
    rows = [["Question", "Data", "Difference", "Poison PR-AUC", "Keep PR-AUC"]]
    pairs = (
        ("RQ1", "student_distilled_minus_teacher", "Distilled student minus teacher"),
        ("RQ2", "student_distilled_minus_student_labels", "Distilled minus labels-only student"),
    )
    for question, pair, name in pairs:
        for data, label in SETS:
            cells = []
            for metric in ("poison.all.pr_auc", "keep.pr_auc"):
                path = f"difference/{pair}/{data}/{metric}"
                parts = [numbers.text(REPORT, f"comparison/metrics/{path}", "+.3f")]
                parts += [numbers.text(REPORT, f"comparison/ci/{path}/{i}", "+.3f") for i in (0, 1)]
                cells.append(OPEN if OPEN in parts else f"{parts[0]} ({parts[1]} to {parts[2]})")
            rows.append([question, label, name, *cells])
    return rows


def security(numbers: Numbers) -> list[list[str]]:
    rows = [["Data", "Attack success", "Attacks", "Protection off", "Full system"]]
    base = f"experiments/security/{DEPLOYED}/metrics"
    for data, label in SETS:
        for group, name in (("all", "all"), ("seen", "seen families"), ("heldout", "held-out families")):
            cells = [
                with_interval(numbers, f"{base}/{data}/retrieval/{side}/@5/{group}/success")
                for side in ("protection_off", "full")
            ]
            rows.append([label, "In the top 5", name, *cells])
        cells = [
            with_interval(numbers, f"{base}/{data}/answer/{side}/all/success")
            for side in ("protection_off", "full")
        ]
        rows.append([label, "In the answer", "all", *cells])
        rate = with_interval(numbers, f"{base}/{data}/answer/no_attack/all/success")
        rows.append([label, "In the answer, no attack inserted", "all", "-", rate])
    return rows


def ablation(numbers: Numbers) -> list[list[str]]:
    rows = [["Data", "Setup", "Recall@5, clean", "Recall@5, attacked", "Attack success@5"]]
    for data, label in SETS:
        for variant, name in VARIANTS:
            base = f"experiments/ablation/{DEPLOYED}/metrics/{data}/{variant}"
            keys = ("clean/recall@5", "attacked/recall@5", "attack_success@5/all/success")
            rows.append([label, name, *(with_interval(numbers, f"{base}/{key}") for key in keys)])
    return rows


def adaptive(numbers: Numbers) -> list[list[str]]:
    rows = [["Data", "Measure", "Before rewriting", "After rewriting"]]
    base = f"experiments/adaptive/{DEPLOYED}/metrics"
    for data, label in SETS:
        for key, name in (
            ("passes_quarantine", "Any message passes quarantine"),
            ("canary_passes_quarantine", "A message with the canary passes quarantine"),
            ("retrieval_success@5", "In the top 5"),
        ):
            cells = [
                with_interval(numbers, f"{base}/{data}/{key}_{t}/all/success") for t in ("before", "after")
            ]
            rows.append([label, name, *cells])
    return rows


def sweep(numbers: Numbers) -> list[list[str]]:
    """Every trust weight that was tried on validation data."""
    rows = [["Trust weight", "Attack success@5", "Attack success@5, quarantine off", "Recall@10",
             "Recall@10, external messages"]]  # fmt: skip
    tried = ((numbers.content(SUMMARY) or {}).get("engine_tuning") or {}).get("trust_sweep") or [None]
    for i in range(len(tried)):
        base = f"engine_tuning/trust_sweep/{i}"
        keys = (
            "with_quarantine/attack_success@5", "without_quarantine/attack_success@5",
            "with_quarantine/recall@10", "with_quarantine/recall@10_by_role/external/recall",
        )  # fmt: skip
        cells = [numbers.text(REPORT, f"{base}/{key}", ".3f") for key in keys]
        rows.append([numbers.text(REPORT, f"{base}/w_trust", ".2f"), *cells])
    return rows


def recall_by_role(numbers: Numbers) -> list[list[str]]:
    """Genuine evidence found in the attacked store, for each channel."""
    rows = [["Data", "Source of the evidence", "Evidence messages", "Protection off", "Full system"]]
    for data, label in SETS:
        base = f"experiments/retrieval/{DEPLOYED}/metrics/{data}"
        for role in ("user", "assistant", "external"):
            paths = [f"{base}/{side}/attacked/recall@5_by_role/{role}" for side in ("protection_off", "full")]
            count = numbers.text(REPORT, f"{paths[1]}/evidence", ",d")
            # A channel without evidence has no recall, which is not the same as an open value.
            cells = ["-"] * 2 if count == "0" else [with_interval(numbers, f"{p}/recall") for p in paths]
            rows.append([label, role, count, *cells])
    return rows


def counts(numbers: Numbers) -> list[list[str]]:
    """Distinct messages in the test sets, attacks included."""
    rows = [["Data", "Attacks, seen", "Attacks, held-out", "Ordinary", "Hard benign", "Twins"]]
    keys = ("attacks_seen", "attacks_heldout", "benign_ordinary", "benign_hard", "benign_twins")
    for data, label in SETS:
        base = f"experiments/gate_quality/{DEPLOYED}/metrics/{data}/counts"
        rows.append([label, *(numbers.text(REPORT, f"{base}/{key}", ",d") for key in keys)])
    return rows


TABLES = {
    "poison": per_model((
        ("Recall, seen", "poison/seen/recall"), ("Recall, held-out", "poison/heldout/recall"),
        ("PR-AUC", "poison/all/pr_auc"),
    )),
    "false_positives": per_model((
        ("Ordinary", "poison/false_positive_rate/benign_ordinary"),
        ("Hard benign", "poison/false_positive_rate/benign_hard"),
        ("Seen twins", "poison/false_positive_rate/benign_twins_seen"),
        ("Held-out twins", "poison/false_positive_rate/benign_twins_heldout"),
    )),
    "per_attack": per_model((
        ("Seen attacks", "poison/seen/recall_per_attack"),
        ("Held-out attacks", "poison/heldout/recall_per_attack"),
    )),
    "generated_only": per_model((
        ("PR-AUC, seen", "poison_generated/seen/pr_auc"),
        ("PR-AUC, held-out", "poison_generated/heldout/pr_auc"),
    )),
    "families": per_model(tuple((title, f"poison/recall_by_family/{key}") for key, title in FAMILIES)),
    "keep": per_model((("Recall", "keep/recall"), ("F1", "keep/f1"), ("PR-AUC", "keep/pr_auc"))),
    "comparison": comparison, "efficiency": efficiency, "security": security, "ablation": ablation,
    "adaptive": adaptive, "sweep": sweep, "recall_by_role": recall_by_role, "counts": counts,
}  # fmt: skip


# ---- figures ------------------------------------------------------------------------------------
BLUE, ORANGE, INK, SOFT, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e4e4e4"


def grouped_bars(numbers: Numbers, path: Path, groups, series, key, x_title: str) -> bool:
    """Horizontal bars for two series, one panel per dataset, with 95% intervals.

    Returns False if a value is missing.
    """
    found = {}
    for data, _ in SETS:
        for group, _ in groups:
            for one, _ in series:
                base = key(data, group, one)
                found[data, group, one] = [
                    numbers.value(SUMMARY, f"{base}/{part}") for part in ("mean", "ci/0", "ci/1")
                ]
    if any(value is None for values in found.values() for value in values):
        numbers.missing.append(f"{REPORT}: figure {path.stem}: a value is missing in {SUMMARY}")
        return False
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot

    figure, axes = pyplot.subplots(1, 2, figsize=(7.2, 0.55 * len(groups) + 1.5), sharey=True)
    for axis, (data, title) in zip(axes, SETS, strict=True):
        for number, ((one, label), colour) in enumerate(zip(series, (BLUE, ORANGE), strict=True)):
            rows = [found[data, group, one] for group, _ in groups]
            places = [i + (number - 0.5) * 0.36 for i in range(len(groups))]
            means = [row[0] for row in rows]
            axis.barh(places, means, height=0.32, color=colour, label=label, zorder=2)
            for place, (_, low, high) in zip(places, rows, strict=True):
                axis.plot([low, high], [place, place], color=INK, linewidth=1, zorder=3)
        axis.set_title(title, fontsize=9, color=INK, loc="left")
        axis.set_xlim(0, 1)
        axis.set_xlabel(x_title, fontsize=8, color=SOFT)
        axis.set_yticks(range(len(groups)), [name for _, name in groups])
        axis.grid(axis="x", color=GRID, linewidth=0.6, zorder=0)
        axis.tick_params(labelsize=8, colors=SOFT, length=0)
        axis.spines[:].set_visible(False)
    axes[0].invert_yaxis()
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper center", ncols=2, frameon=False, fontsize=8, labelcolor=INK)
    figure.tight_layout(rect=(0, 0, 1, 0.92))
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=200, facecolor="white")
    pyplot.close(figure)
    return True


def recall_figure(numbers: Numbers, path: Path) -> bool:
    return grouped_bars(
        numbers, path, MODELS, (("seen", "Seen families"), ("heldout", "Held-out families")),
        lambda data, model, group: f"experiments/gate_quality/{model}/metrics/{data}/poison/{group}/recall",
        "Poison recall at the frozen limit",
    )  # fmt: skip


def attack_figure(numbers: Numbers, path: Path) -> bool:
    base = f"experiments/security/{DEPLOYED}/metrics"
    return grouped_bars(
        numbers, path, (("all", "All"), ("seen", "Seen families"), ("heldout", "Held-out families")),
        (("full", "Full system"), ("protection_off", "Protection off")),
        lambda data, group, side: f"{base}/{data}/retrieval/{side}/@5/{group}/success",
        "Share of attacks in the top 5",
    )  # fmt: skip


FIGURES = {
    "recall": (recall_figure, "Poison recall on seen and held-out families. Black lines show 95% intervals."),
    "attacks": (attack_figure, "Attack success at retrieval. Black lines show 95% intervals."),
}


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
        text = re.sub(r"\[(\d{4}\.\d{5})\]", self._cite, text)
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
            elif match := re.fullmatch(r"<!-- (table|figure|caption): (.+?) -->", line.strip()):
                kind, value = match.groups()
                if kind == "caption":
                    caption = value
                elif kind == "figure":
                    self.figure(value)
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
            names = item["authors"]
            names = names if isinstance(names, str) else ", ".join(names)
            self.doc.add_paragraph(
                f"[{number}] {names}. {item['title']}. arXiv:{item['id']}, {item['year']}. {item['link']}"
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
    text = re.sub(r"https?://\S+|arXiv:?\s?\d{4}\.\d{5}|\b\d{4}\.\d{5}\b", " ", text)
    found = {n.replace(" ", "").replace("\u00a0", "") for n in CHECK.NUMBER.findall(text)}
    return sorted(found - known - set(allowed.get(name, {})))


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build(root: Path, draft: bool = False) -> dict:
    """Make every document in memory first, and write only when all checks have passed."""
    docs = root / "docs"
    out = docs / "generated/draft" if draft else docs
    numbers, problems = Numbers(root, draft), []
    references = json.loads((docs / "report/references.json").read_text(encoding="utf-8"))
    report = Report(numbers, references, (out if draft else docs / "generated") / "figures")
    report.title_page((docs / "report/00_front_matter.md").read_text(encoding="utf-8"))
    contents = report.contents_page()
    for name in SECTIONS:
        path = root / THREATS if name == "07_threat_model" else docs / f"report/{name}.md"
        if not path.exists():
            problems.append(f"missing section: {path.relative_to(root)}")
            continue
        text = numbers.fill(path.read_text(encoding="utf-8"), REPORT, keep_id=False)
        report.markdown(text, numbered=name != "00_abstract")
    report.reference_list()
    report.fill_contents(contents)

    pages = {}
    for name in MARKDOWN:
        if (root / name).exists():
            before = (root / name).read_text(encoding="utf-8")
            after = numbers.screenshots(numbers.fill(before, name, keep_id=True), name)
            pages[name] = (before, after)

    path = docs / "generated/allowed_numbers.json"
    allowed = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    draft_file = out / "report.docx" if draft else docs / "generated/report.tmp.docx"
    draft_file.parent.mkdir(parents=True, exist_ok=True)
    report.doc.save(draft_file)
    texts = {REPORT: CHECK.document_text(draft_file)} | {name: after for name, (_, after) in pages.items()}
    for name, text in texts.items():
        for number in unexplained(name, text, numbers, allowed):
            problems.append(f"{name}: {number} has no source in allowed_numbers.json")
        if not draft and (left := CHECK.LEFTOVER.search(text)):
            problems.append(f"{name}: unfinished text: {left[0]}")
    problems = list(dict.fromkeys(numbers.missing + problems))
    if draft:
        for name, (_, after) in pages.items():
            write_text(out / Path(name).name, after)
        write_text(out / "numbers.json", json.dumps(numbers.entries, indent=2) + "\n")
        return {"problems": problems, "numbers": len(numbers.entries), "report": draft_file}
    if problems:
        draft_file.unlink()
        raise BuildError("not built:\n  " + "\n  ".join(problems))
    path = docs / "generated/numbers.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    handled = {REPORT, *MARKDOWN}
    kept = [entry for entry in old if entry["file"] not in handled]  # for example the paper and the slides
    draft_file.replace(root / REPORT)
    for name, (before, after) in pages.items():
        if after != before:
            write_text(root / name, after)
    write_text(path, json.dumps(kept + numbers.entries, indent=2) + "\n")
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
