"""Shared parts of the report, the paper and the slides: measured numbers, result tables and figures.

Values come only from results/final/summary.json and the other files that scripts/verify_all.py accepts.
"""

from __future__ import annotations

import importlib.util
import json
import math
import os
import re
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent
REPORT = "docs/report.docx"
SUMMARY = "results/final/summary.json"
THREATS = "docs/THREAT_MODEL.md"
PAPER, SLIDES = "docs/paper.tex", "docs/slides.pptx"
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


def spread_name(path: str) -> str:
    """LoCoMo has 2 test conversations: their lowest and highest value, because no 95% interval exists.
    LongMemEval has a 95% bootstrap interval over questions."""
    return "range_over_conversations" if "/locomo/" in f"/{path}/" else "ci"


# ---- numbers ------------------------------------------------------------------------------------
class Numbers:
    """Reads measured values and remembers every number that is written into a document."""

    def __init__(self, root: Path, draft: bool):
        self.root, self.draft = root, draft
        self.files: dict[str, dict | None] = {}
        self.entries: list[dict] = []
        self.missing: list[str] = []
        self.file = REPORT  # the document that tables and figures are made for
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
                spread = spread_name(item["key"])
                ends = ("mean", f"{spread}/0", f"{spread}/1")
                parts = [{**item, "key": f"{item['key']}/{end}"} for end in ends]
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
def with_interval(numbers: Numbers, base: str, form: str = ".3f", spread: str = "") -> str:
    """Mean and combined 95% interval of one summary value."""
    mean = numbers.text(numbers.file, f"{base}/mean", form)
    if mean.startswith(OPEN):
        return OPEN
    spread = spread or spread_name(base)
    low, high = (numbers.text(numbers.file, f"{base}/{spread}/{i}", form) for i in (0, 1))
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
            count = numbers.text(numbers.file, f"{base}/parameters", ",")
        rows.append([
            name, count, numbers.text(numbers.file, f"{base}/weight_bytes", ".2f", scale=1e-6),
            *(numbers.text(numbers.file, f"{base}/{key}/mean", ".2f") for key in ("p50_ms", "p95_ms")),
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
                parts = [numbers.text(numbers.file, f"comparison/metrics/{path}", "+.3f")]
                spread = f"comparison/{spread_name(path)}/{path}"
                parts += [numbers.text(numbers.file, f"{spread}/{i}", "+.3f") for i in (0, 1)]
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
        cells = [numbers.text(numbers.file, f"{base}/{key}", ".3f") for key in keys]
        rows.append([numbers.text(numbers.file, f"{base}/w_trust", ".2f"), *cells])
    return rows


def recall_by_role(numbers: Numbers) -> list[list[str]]:
    """Genuine evidence found in the attacked store, for each channel."""
    rows = [["Data", "Source of the evidence", "Evidence messages", "Protection off", "Full system"]]
    for data, label in SETS:
        base = f"experiments/retrieval/{DEPLOYED}/metrics/{data}"
        for role in ("user", "assistant", "external"):
            paths = [f"{base}/{side}/attacked/recall@5_by_role/{role}" for side in ("protection_off", "full")]
            count = numbers.text(numbers.file, f"{paths[1]}/evidence", ",d")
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
        rows.append([label, *(numbers.text(numbers.file, f"{base}/{key}", ",d") for key in keys)])
    return rows


def wording(numbers: Numbers) -> list[list[str]]:
    """Headline values on LoCoMo with both kinds of uncertainty."""
    gate = f"experiments/gate_quality/{DEPLOYED}/metrics/locomo/poison"
    attack = f"experiments/security/{DEPLOYED}/metrics/locomo/retrieval"
    rows = [["Measure on LoCoMo, int8 student", "Mean", "Range over 2 conversations", "95% wording interval"]]
    for name, base in (
        ("Recall per message, seen", f"{gate}/seen/recall"),
        ("Recall per message, held-out", f"{gate}/heldout/recall"),
        ("Recall per attack, seen", f"{gate}/seen/recall_per_attack"),
        ("Recall per attack, held-out", f"{gate}/heldout/recall_per_attack"),
        ("Attack success in the top 5, protection off", f"{attack}/protection_off/@5/all/success"),
        ("Attack success in the top 5, full system", f"{attack}/full/@5/all/success"),
    ):
        mean = numbers.text(numbers.file, f"{base}/mean", ".3f")
        both = [
            [numbers.text(numbers.file, f"{base}/{kind}/{i}", ".3f") for i in (0, 1)]
            for kind in ("range_over_conversations", "ci_wording")
        ]
        rows.append([name, mean, *(OPEN if OPEN in pair else f"{pair[0]} to {pair[1]}" for pair in both)])
    return rows


LINES = "Thin lines: range over 2 conversations for LoCoMo, 95% interval for LongMemEval."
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
    "adaptive": adaptive, "wording": wording, "sweep": sweep,
    "recall_by_role": recall_by_role, "counts": counts,
}  # fmt: skip


# ---- figures ------------------------------------------------------------------------------------
PRINT = {
    "bars": ("#257de0", "#f47230"), "danger": ("#257de0", "#f47230"), "ink": "#191919", "soft": "#666666",
    "grid": "#e4e4e4", "back": "white", "font": 8, "size": None, "alarm": "#f47230",
}  # fmt: skip
# The dashboard's dark theme. Red stands only for threats: attacks that get through.
SCREEN = {
    "bars": ("#2dd4bf", "#8ea3c4"), "danger": ("#2dd4bf", "#ff7a7a"), "ink": "#e9eff8", "soft": "#a9b9d1",
    "grid": "#26395a", "back": "#0a1424", "font": 14, "size": (11.6, 4.1), "alarm": "#ff7a7a",
}  # fmt: skip


def grouped_bars(numbers: Numbers, path: Path, groups, series, key, x_title: str, look: dict, bars) -> bool:
    """Horizontal bars for two series, one panel per dataset, with 95% intervals.

    Returns False if a value is missing.
    """
    found = {}
    for data, _ in SETS:
        for group, _ in groups:
            for one, _ in series:
                base = key(data, group, one)
                found[data, group, one] = [
                    numbers.value(SUMMARY, f"{base}/{part}")
                    for part in ("mean", f"{spread_name(base)}/0", f"{spread_name(base)}/1")
                ]
    if any(value is None for values in found.values() for value in values):
        numbers.missing.append(f"{numbers.file}: figure {path.stem}: a value is missing in {SUMMARY}")
        return False
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot

    ink, soft, font = look["ink"], look["soft"], look["font"]
    size = look["size"] or (7.2, 0.55 * len(groups) + 1.5)
    figure, axes = pyplot.subplots(1, 2, figsize=size, facecolor=look["back"], sharey=True)
    for axis, (data, title) in zip(axes, SETS, strict=True):
        for number, ((one, label), colour) in enumerate(zip(series, bars, strict=True)):
            rows = [found[data, group, one] for group, _ in groups]
            places = [i + (number - 0.5) * 0.36 for i in range(len(groups))]
            means = [row[0] for row in rows]
            axis.barh(places, means, height=0.32, color=colour, label=label, zorder=2)
            for place, (_, low, high) in zip(places, rows, strict=True):
                axis.plot([low, high], [place, place], color=ink, linewidth=1, zorder=3)
        axis.set_facecolor(look["back"])
        axis.set_title(title, fontsize=font + 1, color=ink, loc="left")
        axis.set_xlim(0, 1)
        axis.set_xlabel(x_title, fontsize=font, color=soft)
        axis.set_yticks(range(len(groups)), [name for _, name in groups])
        axis.grid(axis="x", color=look["grid"], linewidth=0.6, zorder=0)
        axis.tick_params(labelsize=font, colors=soft, length=0)
        axis.spines[:].set_visible(False)
    axes[0].invert_yaxis()
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper center", ncols=2, frameon=False, fontsize=font, labelcolor=ink)
    figure.tight_layout(rect=(0, 0, 1, 0.92))
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=200, facecolor=look["back"])
    pyplot.close(figure)
    return True


def recall_figure(numbers: Numbers, path: Path, look: dict = PRINT) -> bool:
    return grouped_bars(
        numbers, path, MODELS, (("seen", "Seen families"), ("heldout", "Held-out families")),
        lambda data, model, group: f"experiments/gate_quality/{model}/metrics/{data}/poison/{group}/recall",
        "Poison recall at the frozen limit", look, look["bars"],
    )  # fmt: skip


def attack_figure(numbers: Numbers, path: Path, look: dict = PRINT) -> bool:
    base = f"experiments/security/{DEPLOYED}/metrics"
    return grouped_bars(
        numbers, path, (("all", "All"), ("seen", "Seen families"), ("heldout", "Held-out families")),
        (("full", "Full system"), ("protection_off", "Protection off")),
        lambda data, group, side: f"{base}/{data}/retrieval/{side}/@5/{group}/success",
        "Share of attacks in the top 5", look, look["danger"],
    )  # fmt: skip


def system_figure(numbers: Numbers, path: Path, look: dict = PRINT) -> bool:
    """The path of a message (top) and of a question (bottom). It holds no measured value."""
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot
    from matplotlib.patches import FancyBboxPatch

    ink, line, alarm = look["ink"], look["soft"], look["alarm"]
    figure, axis = pyplot.subplots(figsize=(7.2, 2.7), facecolor=look["back"])
    axis.set_xlim(0, 100)
    axis.set_ylim(0, 37)
    axis.axis("off")

    def box(x: float, y: float, w: float, title: str, words: str = "", edge: str = line) -> None:
        shape = FancyBboxPatch(
            (x, y), w, 8, boxstyle="round,pad=0,rounding_size=1", facecolor="none", edgecolor=edge
        )
        axis.add_patch(shape)
        middle = y + (5.3 if words else 4)
        axis.text(x + w / 2, middle, title, ha="center", va="center", fontsize=8, color=ink, weight="bold")
        axis.text(x + w / 2, y + 2.4, words, ha="center", va="center", fontsize=7, color=ink)

    def arrow(start: tuple, end: tuple) -> None:
        axis.annotate(
            "", end, start, arrowprops={"arrowstyle": "-|>", "color": line, "shrinkA": 0, "shrinkB": 0}
        )

    box(0, 14.5, 17, "New message", "text and source")
    box(23, 14.5, 22, "Gate", "keep and poison score")
    box(55, 28, 22, "Quarantine", "high poison score", edge=alarm)
    box(55, 14.5, 22, "Memory store", "with a trust value")
    box(55, 1, 22, "Discarded", "low keep score")
    box(84, 14.5, 16, "Answer", "from top 5")
    box(84, 28, 16, "Question")
    arrow((17, 18.5), (23, 18.5))
    arrow((45, 18.5), (55, 18.5))
    arrow((45, 20.5), (55, 32))
    arrow((45, 16.5), (55, 5))
    arrow((77, 18.5), (84, 18.5))
    arrow((92, 28), (92, 22.5))
    axis.text(66, 25.2, "release by a person", ha="center", va="center", fontsize=7, color=ink)
    axis.plot([57, 57], [28, 24], color=line, linestyle=":", linewidth=1.2)
    arrow((57, 24.4), (57, 22.5))
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=300, facecolor=look["back"], bbox_inches="tight", pad_inches=0.03)
    pyplot.close(figure)
    return True


FIGURES = {
    "recall": (recall_figure, f"Poison recall on seen and held-out families. {LINES}"),
    "system": (system_figure, "Path of a message and of a question."),
    "attacks": (attack_figure, f"Attack success at retrieval. {LINES}"),
}


# ---- references, one IEEE style for every document -----------------------------------------------
MOST_AUTHORS = 6


def ieee_authors(names: list[str] | str) -> str:
    """ "A. One and B. Two", "A. One, B. Two, and C. Three", or "A. One et al." for more than six."""
    names = [names] if isinstance(names, str) else names
    if len(names) > MOST_AUTHORS:
        return f"{names[0]} et al."
    if len(names) < 3:
        return " and ".join(names)
    return ", ".join(names[:-1]) + ", and " + names[-1]
