"""Shared parts of the report, the paper and the slides: measured numbers, result tables, sentences that
depend on the results, and figures.

Values come only from files that code in this repository wrote: see `accepted`. The sentences are chosen by
a fixed rule from the numbers, so they are right whichever model wins.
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
VALIDATION = "results/validation/distill"
DATA = f"{VALIDATION}/data.json"
PAIRS = "results/validation/relation/data_checks.json"
RELATION, TIMELINES = "results/final/relation.json", "results/final/timelines.json"
PAPER, SLIDES = "docs/paper.tex", "docs/slides.pptx"
OPEN = "Not measured yet"
MARK = re.compile(OPEN + r" \[NM:([\w-]+)\]|<!--NM:([\w-]+)-->.*?<!--/NM-->")
SHOT = re.compile(r"Not captured yet \[NM:([\w-]+-shot-(\w+))\]")
SECTIONS = (
    "00_abstract", "01_introduction", "02_literature_review", "03_problem_statement", "04_objectives",
    "05_methodology", "06_system_design", "07_implementation", "08_results", "09_discussion",
    "10_limitations", "11_ethics", "12_conclusion", "13_future_work",
)  # fmt: skip
MARKDOWN = (
    "README.md", "docs/VIVA_GUIDE.md", "docs/DEMO_SCRIPT.md", "docs/DATA_CARD.md", "docs/MODEL_CARD.md",
    "docs/THREAT_MODEL.md", "docs/RELATED_WORK.md",
)  # fmt: skip
TEACHER, KABIR, BASE = "DeBERTa-v3-base (teacher)", "Kabir (distilled)", "Kabir-Base (no distillation)"
WORDS = "Word model (TF-IDF)"
STUDENTS = (("kabir", KABIR), ("kabir_base", BASE))
QUALITY = (("precision", "Precision"), ("recall", "Recall"), ("f1", "F1"), ("pr_auc", "PR-AUC"))


class BuildError(Exception):
    """The documents cannot be built as asked."""


def _checker():
    """The final check itself, so that the build and the check share one set of rules."""
    spec = importlib.util.spec_from_file_location("verify_all", HOME / "scripts/verify_all.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CHECK = _checker()
SUMMARY = FINAL = CHECK.SUMMARY  # the final distillation test
ANALYSIS = "results/final/distillation_analysis.json"  # paired intervals
accepted = CHECK.SOURCES.fullmatch  # files written by code, from which a document may take numbers


def find(node, key: str):
    """The value at `a/b/c`, or None. A name in the file may itself hold one slash ("kabir/seed0")."""
    parts = key.split("/")
    while parts:
        name = parts.pop(0)
        if isinstance(node, list) and name.isdigit() and int(name) < len(node):
            node = node[int(name)]
        elif isinstance(node, dict) and name in node:
            node = node[name]
        elif isinstance(node, dict) and parts and f"{name}/{parts[0]}" in node:
            node = node[f"{name}/{parts.pop(0)}"]
        else:
            return None
    return node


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
        if not accepted(source):
            raise BuildError(f"{source} is not an accepted source of measured numbers")
        if source not in self.files:
            path = self.root / source
            content = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
            final = source.startswith("results/final/")
            if content is not None and final and content.get("kind") != "final":
                raise BuildError(f"{source} is of kind {content.get('kind')!r}, not final")
            self.files[source] = content
        return self.files[source]

    def value(self, source: str, key: str) -> float | None:
        node = find(self.content(source), key)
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
            if "sentence" in item:
                shown = [SENTENCES[item["sentence"]](self, file) or f"{OPEN} [NM:{name}]"]
                if shown[0].startswith(OPEN):
                    self.missing.append(f"{file}: {name}: the results for this sentence are missing")
                template = "{}"
            else:
                template, parts = item.get("template", "{}"), item.get("parts", [item])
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


# ---- the final distillation test ------------------------------------------------------------------
def seeds(numbers: Numbers) -> list[int]:
    return (numbers.content(FINAL) or {}).get("seeds") or []


def model_keys(numbers: Numbers) -> dict[str, str]:
    """The entry of each model that has size and speed: the teacher, and both students of the app's seed."""
    final = numbers.content(FINAL) or {}
    found = {"teacher": next((k for k in final.get("models", {}) if k.startswith("teacher/")), "teacher")}
    return found | {name: f"{name}/seed{final.get('app_seed')}" for name, _ in STUDENTS}


def final_text(numbers: Numbers, key: str, form: str = ".3f", scale=1, file: str = "") -> str:
    return numbers.text(file or numbers.file, key, form, FINAL, scale)


def over_seeds(numbers: Numbers, model: str, measure: str, file: str = "") -> str:
    """Mean and standard deviation of a student, or only its value if one seed was finished."""
    mean = final_text(numbers, f"summary/{model}/{measure}/mean", file=file)
    if mean.startswith(OPEN) or len(seeds(numbers)) < 2:
        return mean
    std = final_text(numbers, f"summary/{model}/{measure}/std", file=file)
    return OPEN if std.startswith(OPEN) else f"{mean} ± {std}"


# ---- tables ---------------------------------------------------------------------------------------
def quality(numbers: Numbers) -> list[list[str]]:
    rows = [["Model", *(title for _, title in QUALITY)]]
    teacher = model_keys(numbers)["teacher"]
    rows.append([TEACHER, *(final_text(numbers, f"models/{teacher}/test/{m}") for m, _ in QUALITY)])
    for name, title in STUDENTS:
        rows.append([title, *(over_seeds(numbers, name, m) for m, _ in QUALITY)])
    rows.append([WORDS, *(final_text(numbers, f"models/word_model/test/{m}") for m, _ in QUALITY)])
    return rows


def cost(numbers: Numbers) -> list[list[str]]:
    rows = [["Model", "Parameters", "File size, MB", "CPU p50, ms", "CPU p95, ms"]]
    for name, title in (("teacher", TEACHER), *STUDENTS):
        base = f"models/{model_keys(numbers)[name]}"
        rows.append([
            title, final_text(numbers, f"{base}/parameters", ",d"),
            final_text(numbers, f"{base}/weight_bytes", ".1f", 1e-6),
            *(final_text(numbers, f"{base}/cpu/{key}", ".2f") for key in ("p50_ms", "p95_ms")),
        ])  # fmt: skip
    return rows


def agreement(numbers: Numbers) -> list[list[str]]:
    rows = [["Compared with the teacher", "Same decision", "Cohen's kappa", "Rank correlation"]]
    for name, title in STUDENTS:
        keys = ("same_decision", "kappa", "score_rank_correlation")
        rows.append([title, *(over_seeds(numbers, name, key) for key in keys)])
    return rows


def per_seed(numbers: Numbers) -> list[list[str]]:
    rows = [["Seed", "Model", *(title for _, title in QUALITY)]]
    for seed in seeds(numbers) or ["-"]:
        for name, title in STUDENTS:
            base = f"models/{name}/seed{seed}/test"
            rows.append([str(seed), title, *(final_text(numbers, f"{base}/{m}") for m, _ in QUALITY)])
    return rows


def validation(numbers: Numbers) -> list[list[str]]:
    """What was known before the test: every finished model on the validation conversations."""
    rows = [["Model", "Best epoch", *(title for _, title in QUALITY)]]
    runs = [(TEACHER, "teacher_seed0")]
    runs += [(f"{title}, seed {s}", f"{name}_seed{s}") for s in seeds(numbers) for name, title in STUDENTS]
    for title, file in runs:
        source = f"{VALIDATION}/{file}.json"
        epoch = numbers.text(numbers.file, "best_epoch", "d", source)
        cells = [numbers.text(numbers.file, f"val/{m}", ".3f", source) for m, _ in QUALITY]
        rows.append([title, epoch, *cells])
    source = f"{VALIDATION}/baseline.json"
    cells = [numbers.text(numbers.file, f"val/{m}", ".3f", source) for m, _ in QUALITY]
    return [*rows, [WORDS, "-", *cells]]


SPLITS = (("train", "Train", "6"), ("val", "Validation", "2"), ("test", "Test", "2"))


def keep_data(numbers: Numbers) -> list[list[str]]:
    rows = [["Split", "Conversations", "Messages", "Marked as worth remembering"]]
    for split, title, conversations in SPLITS:
        cells = [
            numbers.text(numbers.file, f"{split}/{k}", ",d", DATA) for k in ("messages", "worth_remembering")
        ]
        rows.append([title, conversations, *cells])
    return rows


def relation_data(numbers: Numbers) -> list[list[str]]:
    rows = [["Split", "Pairs", "Topics", "Different old memories", "Share of hard cases"]]
    keys = (("pairs", "d"), ("topics", "d"), ("distinct_old_texts", "d"), ("hard_case_share", ".3f"))
    for split, title, _ in SPLITS:
        cells = [numbers.text(numbers.file, f"counts/{split}/{k}", form, PAIRS) for k, form in keys]
        rows.append([title, *cells])
    return rows


def relation_words(numbers: Numbers) -> list[list[str]]:
    rows = [["The word model sees", "Macro-F1 on validation", "Highest value allowed"]]
    for view, title in (("new_only", "only the new message"), ("old_only", "only the old memory"),
                        ("both_texts", "both texts")):  # fmt: skip
        score = numbers.text(numbers.file, f"word_model/{view}/val_macro_f1", ".3f", PAIRS)
        limit = "no limit"
        if view != "both_texts":
            limit = numbers.text(numbers.file, f"limits/{view}_macro_f1", ".2f", PAIRS)
        rows.append([title, score, limit])
    return rows


def _mean_and_spread(numbers: Numbers, source: str, key: str) -> str:
    mean = numbers.text(numbers.file, f"{key}/mean", ".3f", source)
    return f"{mean} ± {numbers.text(numbers.file, f'{key}/std', '.3f', source)}"


def relation_final(numbers: Numbers) -> list[list[str]]:
    """Final test of the relation decision, on new topics and on the hidden pairs."""
    measures = (("test", "macro_f1"), ("hidden", "macro_f1"), ("test", "replaces_recall"),
                ("test", "wrong_replacements"), ("hidden", "wrong_replacements"))  # fmt: skip
    rows = [["Method", "Macro-F1, test", "Macro-F1, hidden", "Replacements found, test",
             "Wrong replacements, test", "Wrong replacements, hidden"]]  # fmt: skip
    for key, title in (("teacher/seed0", TEACHER), ("kabir", KABIR), ("kabir_base", BASE),
                       ("word_model", WORDS), ("rule", "Rule of the app")):  # fmt: skip
        if key in ("kabir", "kabir_base"):
            cells = [_mean_and_spread(numbers, RELATION, f"summary/{key}/{s}/{m}") for s, m in measures]
        else:
            cells = [
                numbers.text(numbers.file, f"models/{key}/{s}/{m}", ".3f", RELATION) for s, m in measures
            ]
        rows.append([title, *cells])
    return rows


def timelines_final(numbers: Numbers) -> list[list[str]]:
    """The whole memory on timelines of changing facts, when every fact is stored."""
    measures = ("current_right", "past_right", "outdated_first", "true_facts_lost", "other_messages_lost")
    rows = [["Method", "Current value right", "Past value right", "Outdated value first", "True facts lost",
             "Other messages lost"]]  # fmt: skip
    for key, title in (("always_add", "Store everything"), ("threshold", "Replace if similar"),
                       ("newest_wins", "Newest wins"), ("rule", "Rule of the app"),
                       ("teacher/seed0", TEACHER),
                       ("kabir", KABIR), ("kabir_base", BASE),
                       ("no_versions", "Kabir seed 0 without versions"),
                       ("no_merging_or_linking", "Kabir seed 0 without merging and linking"),
                       ("true_relation", "True relation given (upper limit)")):  # fmt: skip
        if key in ("kabir", "kabir_base"):
            cells = [
                _mean_and_spread(numbers, TIMELINES, f"summary/{key}/all_facts_stored/{m}") for m in measures
            ]
        else:
            cells = [numbers.text(numbers.file, f"systems/{key}/all_facts_stored/{m}", ".3f", TIMELINES)
                     for m in measures]  # fmt: skip
        rows.append([title, *cells])
    return rows


TABLES = {
    "relation_final": relation_final, "timelines_final": timelines_final,
    "quality": quality, "cost": cost, "agreement": agreement, "per_seed": per_seed,
    "validation": validation, "keep_data": keep_data, "relation_data": relation_data,
    "relation_words": relation_words,
}  # fmt: skip


# ---- sentences that depend on the results ---------------------------------------------------------
# The rule: a difference between two means counts only if it is larger than the
# larger of the two standard deviations over the seeds. With one seed nothing is decided. The paired intervals
# make the reading stricter: a gain is called proven only if every sign agrees.
def spread(numbers: Numbers, measure: str, *models: str) -> float | None:
    found = [numbers.value(FINAL, f"summary/{m}/{measure}/std") for m in models]
    return None if None in found else max(found)


def verdict(difference: float, limit: float | None) -> str:
    if limit is None:
        return "unknown"
    return "same" if abs(difference) <= limit else "higher" if difference > 0 else "lower"


def students_verdict(numbers: Numbers, measure: str = "pr_auc") -> str | None:
    """Kabir against Kabir-Base, or None while there is no final test."""
    means = [numbers.value(FINAL, f"summary/{m}/{measure}/mean") for m, _ in STUDENTS]
    if None in means:
        return None
    return verdict(means[0] - means[1], spread(numbers, measure, "kabir", "kabir_base"))


def _mean(numbers: Numbers, file: str, model: str, measure: str = "pr_auc") -> str:
    mean = final_text(numbers, f"summary/{model}/{measure}/mean", file=file)
    if len(seeds(numbers)) < 2:
        return mean
    std = final_text(numbers, f"summary/{model}/{measure}/std", file=file)
    return f"{mean} (standard deviation {std})"


def _analysis(numbers: Numbers, key: str):
    return find(numbers.content(ANALYSIS), key)


def _interval(numbers: Numbers, file: str, pair: str, measure: str) -> str:
    low, high = (numbers.text(file, f"comparisons/{pair}/{measure}/{end}", ".3f", ANALYSIS)
                 for end in ("low", "high"))  # fmt: skip
    return f"from {low} to {high}"


def _runs(numbers: Numbers) -> str:
    count = len(seeds(numbers))
    return "with one seed" if count == 1 else f"as a mean over {count} seeds"


def _ready(numbers: Numbers) -> bool:
    return students_verdict(numbers) is not None and numbers.content(ANALYSIS) is not None


def gain_is_proven(numbers: Numbers) -> bool:
    """Only if every sign agrees: the rule, all seeds, and the intervals of both measures."""
    pair = "comparisons/kabir_minus_kabir_base"
    lows = [_analysis(numbers, f"{pair}/{m}/low") for m in ("pr_auc", "f1")]
    every = _analysis(numbers, "seeds_where_kabir_has_higher_pr_auc") == len(seeds(numbers)) > 1
    return students_verdict(numbers) == "higher" and every and min(lows) > 0


def rq1_short(numbers: Numbers, file: str) -> str | None:
    if not _ready(numbers):
        return None
    score = final_text(numbers, f"models/{model_keys(numbers)['teacher']}/test/pr_auc", file=file)
    start = f"Kabir reaches a test PR-AUC of {_mean(numbers, file, 'kabir')}, the teacher {score}."
    found = _analysis(numbers, "comparisons/teacher_minus_kabir/pr_auc")
    if not found["clear"]:
        return (
            f"{start} This difference is not clear on our test, which does not mean that the two are equal."
        )
    return f"{start} On our test, {'the teacher' if found['difference'] > 0 else 'Kabir'} is clearly better."


def rq1_teacher(numbers: Numbers, file: str) -> str | None:
    """The same reading as `rq1_short`, for places that have just given the score of Kabir."""
    whole = rq1_short(numbers, file)
    if whole is None:
        return None
    score = final_text(numbers, f"models/{model_keys(numbers)['teacher']}/test/pr_auc", file=file)
    end = whole.split(". ", 1)[1].replace("This difference", "Its difference from Kabir")
    return f"The teacher reaches a test PR-AUC of {score}. {end}"


def rq1_more(numbers: Numbers, file: str) -> str | None:
    """The interval of the difference to the teacher, and F1."""
    if not _ready(numbers):
        return None
    teacher = f"models/{model_keys(numbers)['teacher']}/test/f1"
    own, mean = numbers.value(FINAL, teacher), numbers.value(FINAL, "summary/kabir/f1/mean")
    end = "The F1 of the teacher is higher than that of Kabir" if own > mean else (
        "The F1 of the teacher is not higher than that of Kabir")  # fmt: skip
    return (
        f"The interval for the PR-AUC of the teacher minus that of Kabir goes "
        f"{_interval(numbers, file, 'teacher_minus_kabir', 'pr_auc')}. {end}: "
        f"{final_text(numbers, teacher, file=file)} against {_mean(numbers, file, 'kabir', 'f1')}. The "
        f"interval for this difference goes {_interval(numbers, file, 'teacher_minus_kabir', 'f1')}."
    )


def rq1_ratio(numbers: Numbers, file: str) -> str | None:
    if not _ready(numbers):
        return None
    small, fast = (
        numbers.text(file, f"times_{k}_than_teacher", ".1f", ANALYSIS) for k in ("smaller", "faster")
    )
    return (
        f"Kabir is {small} times smaller than the teacher and {fast} times faster on the CPU of our laptop."
    )


def rq1_cost(numbers: Numbers, file: str) -> str | None:
    ratio = rq1_ratio(numbers, file)
    if ratio is None:
        return None
    keys, said = model_keys(numbers), []
    for name in ("kabir", "teacher"):
        base = f"models/{keys[name]}"
        said.append([
            final_text(numbers, f"{base}/parameters", ",d", file=file),
            final_text(numbers, f"{base}/weight_bytes", ".1f", 1e-6, file=file),
            final_text(numbers, f"{base}/cpu/p50_ms", ".2f", file=file),
        ])  # fmt: skip
    small, large = said
    return (
        f"{ratio} Kabir has {small[0]} parameters and a file of {small[1]} MB. The teacher has {large[0]} "
        f"parameters and a file of {large[1]} MB. One message takes {small[2]} ms with Kabir and {large[2]} "
        f"ms with the teacher (median)."
    )


def rq2_short(numbers: Numbers, file: str) -> str | None:
    if not _ready(numbers):
        return None
    pair = "comparisons/kabir_minus_kabir_base/pr_auc/difference"
    means = [_mean(numbers, file, name) for name, _ in STUDENTS]
    start = f"Kabir reaches a test PR-AUC of {means[0]}, Kabir-Base {means[1]}."
    gain = _analysis(numbers, pair)
    if gain <= 0:
        return f"{start} Kabir is not higher, so distillation did not help on this data."
    ahead = numbers.text(file, "seeds_where_kabir_has_higher_pr_auc", "d", ANALYSIS)
    size, wide = numbers.text(file, pair, ".3f", ANALYSIS), spread(numbers, "pr_auc", "kabir", "kabir_base")
    place = f"and Kabir is higher for {ahead} of {len(seeds(numbers))} seeds"
    if gain_is_proven(numbers):
        end = "All our checks agree that distillation helped on this data."
        return f"{start} The gain is {size}, {place}. {end}"
    if not wide:
        return (
            f"{start} The gain is {size}, but one seed is not enough to decide whether distillation helped."
        )
    against = (
        "smaller than" if gain < 0.8 * wide else "about as large as" if gain < 1.5 * wide else "larger than"
    )
    return (
        f"{start} The gain is {size}, {against} the spread over the seeds, {place}. This is a small gain on "
        "this data, not a proven one."
    )


def rq2_more(numbers: Numbers, file: str) -> str | None:
    """The simple rule, the interval, and whether F1 tells the same story."""
    if not _ready(numbers):
        return None
    pair, found = "kabir_minus_kabir_base", students_verdict(numbers)
    gain = numbers.text(file, f"comparisons/{pair}/pr_auc/difference", ".4f", ANALYSIS)
    model = max(
        (name for name, _ in STUDENTS), key=lambda n: numbers.value(FINAL, f"summary/{n}/pr_auc/std") or 0
    )
    wide = final_text(numbers, f"summary/{model}/pr_auc/std", ".4f", file=file)
    rule = {
        "higher": f"Our simple rule is met: the gain is {gain} and the larger standard deviation is {wide}.",
        "same": f"Our simple rule is not met: the difference is {gain} and the larger standard "
        f"deviation is {wide}.",
        "lower": f"Kabir is lower by more than the larger standard deviation, which is {wide}.",
        "unknown": "With one seed, our simple rule decides nothing.",
    }[found]
    if found == "higher" and float(gain) < 1.1 * float(wide):
        rule = rule.replace("is met", "is only just met")
    low, high = (_analysis(numbers, f"comparisons/{pair}/pr_auc/{end}") for end in ("low", "high"))
    place = "It lies above 0" if low > 0 else "It lies below 0" if high < 0 else "It includes 0"
    clear = _analysis(numbers, f"comparisons/{pair}/f1/clear")
    means = [_mean(numbers, file, name, "f1") for name, _ in STUDENTS]
    return (
        f"{rule} The interval for the PR-AUC difference goes {_interval(numbers, file, pair, 'pr_auc')}. "
        f"{place}, but it covers only the choice of messages. It does not cover the choice of the two test "
        f"conversations or a new training run. F1 is {means[0]} for Kabir and {means[1]} for Kabir-Base. The "
        f"interval for this difference goes {_interval(numbers, file, pair, 'f1')}, "
        f"so it is {'' if clear else 'not '}clear."
    )


def on_validation(numbers: Numbers, file: str) -> str | None:
    """Both students on validation, seed by seed. This was known before the test."""
    if not _ready(numbers):
        return None
    said, gaps = [], []
    for seed in seeds(numbers):
        files = [f"{VALIDATION}/{name}_seed{seed}.json" for name, _ in STUDENTS]
        a, b = (numbers.value(source, "val/pr_auc") for source in files)
        if a is None or b is None:
            return None
        gaps.append(abs(a - b))
        a, b = (numbers.text(file, "val/pr_auc", ".3f", source) for source in files)
        said.append(f"{a} and {b} (seed {seed})")
    start = "almost the same PR-AUC" if max(gaps) < 0.005 else "these values of PR-AUC"
    return f"On the validation conversations, Kabir and Kabir-Base had {start}: {', '.join(said)}."


def validation_short(numbers: Numbers, file: str) -> str | None:
    listed = len(numbers.entries)
    whole = on_validation(numbers, file)
    if whole is None:
        return None
    if "almost the same" in whole:
        del numbers.entries[listed:]  # the short sentence shows no number, so none may be listed for it
        return "On the validation conversations, the two students were almost equal."
    return whole


def word_model(numbers: Numbers, file: str) -> str | None:
    if not _ready(numbers):
        return None
    base = "models/word_model/test"
    score, second = (final_text(numbers, f"{base}/{m}", file=file) for m in ("pr_auc", "f1"))
    others = [k for k in numbers.content(FINAL)["models"] if k != "word_model"]
    below = {
        m: [
            k
            for k in others
            if numbers.value(FINAL, f"models/{k}/test/{m}") <= numbers.value(FINAL, f"{base}/{m}")
        ]
        for m in ("pr_auc", "f1")
    }
    names = {"teacher": "the teacher", "kabir": "Kabir", "kabir_base": "Kabir-Base"}
    said = []
    for measure, title in (("pr_auc", "PR-AUC"), ("f1", "F1")):
        low = [f"{names[k.split('/')[0]]} with seed {k.rsplit('seed', 1)[1]}" for k in below[measure]]
        text = f"In {title}, every run of the neural models is above it."
        if low:
            text = f"In {title}, {len(low)} of {len(others)} neural runs {'is' if len(low) == 1 else 'are'} not above it: {', '.join(low)}."  # noqa: E501
        said.append(text)
    return f"The word model reaches a test PR-AUC of {score} and an F1 of {second}. {' '.join(said)}"


def agree(numbers: Numbers, file: str) -> str | None:
    if not _ready(numbers):
        return None
    keys = (
        ("same_decision", "same decision"),
        ("kappa", "kappa"),
        ("score_rank_correlation", "rank correlation"),
    )
    said, higher = [], 0
    for key, title in keys:
        a, b = (numbers.value(FINAL, f"summary/{name}/{key}/mean") for name, _ in STUDENTS)
        higher += a > b
        a, b = (final_text(numbers, f"summary/{name}/{key}/mean", file=file) for name, _ in STUDENTS)
        said.append(f"{title} {a} against {b}")
    end = {
        3: "Kabir is closer to the teacher in all three. This is what distillation should do. It does not by "
        "itself make the decisions more correct.",
        0: "Kabir is not closer to the teacher, which we did not expect.",
    }.get(higher, "The three measures do not all point the same way.")
    return f"Agreement with the teacher, Kabir against Kabir-Base: {', '.join(said)}. {end}"


def app_seed(numbers: Numbers, file: str) -> str | None:
    if not _ready(numbers):
        return None
    chosen = numbers.content(FINAL)["app_seed"]
    scores = {s: numbers.value(FINAL, f"models/kabir/seed{s}/test/pr_auc") for s in seeds(numbers)}
    own = final_text(numbers, f"models/kabir/seed{chosen}/test/pr_auc", file=file)
    place = ""
    if len(scores) > 1:
        rank = sorted(scores, key=scores.get).index(chosen)
        place = {
            0: ", the lowest of the Kabir seeds",
            len(scores) - 1: ", the highest of the Kabir seeds",
        }.get(rank, "")
    return (
        f"The application uses seed {chosen} of Kabir. It had the best validation PR-AUC and was chosen "
        f"before the test. On the test it reaches a PR-AUC of {own}{place}. "
        "We did not change the choice afterwards."
    )


def teacher_gate(numbers: Numbers, file: str) -> str | None:
    source = f"{VALIDATION}/teacher_check.json"
    check = numbers.content(source)
    if check is None:
        return None
    gain, low, high, need = (
        numbers.text(file, key, form, source)
        for key, form in (
            ("pr_auc_gain_over_word_model", ".3f"),
            ("interval_95/0", ".3f"),
            ("interval_95/1", ".3f"),
            ("needed_gain", ".2f"),
        )
    )
    end = "passed the check" if check["passed"] else "did not pass the check, so it was not distilled"
    return (
        f"On validation, the PR-AUC of the teacher is higher than that of the word model by {gain}. The "
        f"interval from resampled messages goes from {low} to {high}, and the needed gain was {need}. "
        f"The teacher {end}."
    )


def soft_scores(numbers: Numbers, file: str) -> str | None:
    source = f"{VALIDATION}/soft_scores.json"
    check = numbers.content(source)
    if check is None:
        return None
    rows, distinct = (numbers.text(file, k, ",d", source) for k in ("rows", "distinct_values"))
    worst = numbers.text(file, "largest_difference_when_64_rows_are_scored_again", ".6f", source)
    end = "All checks passed." if check["passed"] else "At least one check failed."
    return (
        f"The teacher gave a soft score to {rows} training messages, with {distinct} different values. When "
        f"64 of them were scored again one by one, the largest difference was {worst}. {end}"
    )


def reasons(numbers: Numbers, file: str) -> str | None:
    """Possible explanations. They were not tested, and the text says so."""
    if not _ready(numbers) or numbers.content(DATA) is None:
        return None
    if gain_is_proven(numbers):
        return (
            "A possible reason is that a soft score says more than a yes or no, because it also shows how "
            "sure the teacher is. We did not test this explanation."
        )
    rows = numbers.text(file, "train/messages", ",d", DATA)
    return (
        "There are several possible reasons why the teacher adds little or nothing. We did not test them. "
        f"There are only {rows} training messages. The labels are indirect and noisy, and the teacher "
        "learned the same noise. In a yes or no task, the labels may already hold most of the information. "
        "The temperature and alpha were fixed and not tuned. And the teacher itself is only a little better "
        "than the students, so it has little to pass on."
    )


SENTENCES = {
    "rq1_short": rq1_short, "rq1_teacher": rq1_teacher, "rq1_more": rq1_more, "rq1_ratio": rq1_ratio,
    "rq1_cost": rq1_cost, "rq2_short": rq2_short, "rq2_more": rq2_more, "on_validation": on_validation,
    "validation_short": validation_short, "word_model": word_model, "agree": agree, "app_seed": app_seed,
    "teacher_gate": teacher_gate, "soft_scores": soft_scores, "reasons": reasons,
    "runs": lambda numbers, file: _runs(numbers) if seeds(numbers) else None,
}  # fmt: skip


# ---- figures ------------------------------------------------------------------------------------
# One colour for each model in every figure. Both sets passed the colour-blindness check of the palette.
PRINT = {
    "teacher": "#0f8a6a", "kabir": "#257de0", "kabir_base": "#e8661f", "word_model": "#777777",
    "ink": "#191919", "soft": "#666666", "grid": "#e4e4e4", "back": "white", "font": 8, "width": 7.2,
}  # fmt: skip
SCREEN = {
    "teacher": "#8b8cf5", "kabir": "#12a594", "kabir_base": "#dd7a3a", "word_model": "#8ea3c4",
    "ink": "#e9eff8", "soft": "#a9b9d1", "grid": "#26395a", "back": "#0a1424", "font": 13, "width": 11.6,
}  # fmt: skip


def _canvas(look: dict, height: float, panels: int = 1, ratios=None):
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot

    size = (look["width"], height * look["width"] / 7.2)
    figure, axes = pyplot.subplots(
        1, panels, figsize=size, facecolor=look["back"], squeeze=False, width_ratios=ratios
    )
    for axis in axes[0]:
        axis.set_facecolor(look["back"])
        axis.tick_params(labelsize=look["font"], colors=look["soft"], length=0)
        axis.spines[:].set_visible(False)
    return figure, axes[0]


def _save(figure, path: Path, look: dict, **more) -> bool:
    from matplotlib import pyplot

    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=250, facecolor=look["back"], **more)
    pyplot.close(figure)
    return True


def _absent(numbers: Numbers, path: Path, what: str) -> bool:
    numbers.missing.append(f"{numbers.file}: figure {path.stem}: {what}")
    return False


def test_figure(numbers: Numbers, path: Path, look: dict = PRINT) -> bool:
    """Test PR-AUC. One dot for each seed, and a line at the mean."""
    keys = model_keys(numbers)
    rows = [("teacher", TEACHER, [numbers.value(FINAL, f"models/{keys['teacher']}/test/pr_auc")])]
    for name, title in STUDENTS:
        values = [numbers.value(FINAL, f"models/{name}/seed{s}/test/pr_auc") for s in seeds(numbers)]
        rows.append((name, title, values or [None]))
    rows.append(("word_model", WORDS, [numbers.value(FINAL, "models/word_model/test/pr_auc")]))
    chance = numbers.value(FINAL, "test_share_worth_remembering")
    if chance is None or any(v is None for _, _, values in rows for v in values):
        return _absent(numbers, path, f"a value is missing in {FINAL}")
    figure, (axis,) = _canvas(look, 2.5)
    font = look["font"]
    for place, (name, _, values) in enumerate(rows):
        mean = sum(values) / len(values)
        axis.barh(place, mean, height=0.42, color=look[name], alpha=0.35, linewidth=0, zorder=2)
        axis.plot([mean, mean], [place - 0.21, place + 0.21], color=look[name], linewidth=2, zorder=3)
        axis.scatter(
            values, [place] * len(values), s=font * 4.5, color=look[name], edgecolors=look["back"],
            linewidths=1, zorder=4,
        )  # fmt: skip
        axis.text(max(values) + 0.02, place, f"{mean:.3f}", va="center", fontsize=font + 1, color=look["ink"])
    axis.axvline(chance, color=look["soft"], linewidth=1, linestyle=":", zorder=1)
    axis.text(chance + 0.008, -0.62, "guessing", fontsize=font, color=look["soft"], va="center")
    axis.set_yticks(range(len(rows)), [title for _, title, _ in rows])
    for label in axis.get_yticklabels():
        label.set_color(look["ink"])
    axis.set_xlim(0, 1)
    axis.set_ylim(len(rows) - 0.5, -0.9)
    axis.set_xlabel(
        "PR-AUC on the test conversations. Dots: single seeds. Line: mean.", fontsize=font, color=look["soft"]
    )
    axis.grid(axis="x", color=look["grid"], linewidth=0.6, zorder=0)
    figure.tight_layout()
    return _save(figure, path, look)


def curves_figure(numbers: Numbers, path: Path, look: dict = PRINT) -> bool:
    """Validation PR-AUC after each epoch, and the two parts of Kabir's training loss."""
    runs = {"teacher": [numbers.content(f"{VALIDATION}/teacher_seed0.json")]}
    for name, _ in STUDENTS:
        runs[name] = [numbers.content(f"{VALIDATION}/{name}_seed{s}.json") for s in seeds(numbers)]
    if any(not found or None in found for found in runs.values()):
        return _absent(numbers, path, f"a training report is missing in {VALIDATION}")
    figure, (left, right) = _canvas(look, 2.7, 2, (1.15, 1))
    font = look["font"]
    titles = {"teacher": TEACHER} | dict(STUDENTS)
    for name, found in runs.items():
        for number, run in enumerate(found):
            points = [(h["epoch"], h["val_pr_auc"]) for h in run["history"]]
            style = {"color": look[name], "linewidth": 1.6, "alpha": 0.9}
            left.plot(*zip(*points, strict=True), label=titles[name] if number == 0 else None, **style)
            best = next(p for p in points if p[0] == run["best_epoch"])
            left.scatter(*best, s=font * 3.5, color=look[name], edgecolors=look["back"], zorder=4)
    for number, run in enumerate(runs["kabir"]):
        rows = [h for h in run["history"] if "train_distillation_loss" in h]
        for key, line, label in (
            ("train_distillation_loss", "-", "Distillation loss"),
            ("train_label_loss", "--", "Label loss"),
        ):
            shown = [(h["epoch"], h[key]) for h in rows]
            right.plot(
                *zip(*shown, strict=True), line, color=look["kabir"], linewidth=1.6,
                label=label if number == 0 else None,
            )  # fmt: skip
    left.set_title("Validation PR-AUC (dot: epoch that was kept)", fontsize=font + 1, loc="left")
    right.set_title("Training loss of Kabir", fontsize=font + 1, loc="left")
    for axis in (left, right):
        axis.title.set_color(look["ink"])
        axis.set_xlabel("Epoch", fontsize=font, color=look["soft"])
        axis.xaxis.get_major_locator().set_params(integer=True)
        axis.set_ylim(bottom=0)
        axis.grid(axis="y", color=look["grid"], linewidth=0.6, zorder=0)
        axis.legend(frameon=False, fontsize=font, labelcolor=look["ink"], loc="lower right")
    right.legend(frameon=False, fontsize=font, labelcolor=look["ink"], loc="upper right")
    right.margins(y=0.15)
    figure.tight_layout()
    return _save(figure, path, look)


class Board:
    """Boxes and arrows on a field of 100 units."""

    def __init__(self, look: dict, height: float):
        self.look = look
        self.figure, (self.axis,) = _canvas(look, height)
        self.axis.set_xlim(0, 100)
        self.axis.set_ylim(0, height * 100 / 7.2)
        self.axis.axis("off")
        self.figure.subplots_adjust(0, 0, 1, 1)

    def box(self, x, y, w, h, title, words="", edge="soft", dashed=False) -> None:
        from matplotlib.patches import FancyBboxPatch

        look = self.look
        shape = FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0,rounding_size=1", facecolor=look["back"],
            edgecolor=look[edge], linewidth=1.8 if edge != "soft" else 1, linestyle="--" if dashed else "-",
        )  # fmt: skip
        self.axis.add_patch(shape)
        lines = words.count("\n") + 1 if words else 0
        middle = y + h / 2 + lines * 1.35
        self.text(x + w / 2, middle, title, weight="bold")
        if words:
            self.text(x + w / 2, middle - 1.6, words, size=-0.7, va="top")

    def text(self, x, y, words, size=0.0, va="center", ha="center", weight="normal", ink="ink") -> None:
        look = self.look
        self.axis.text(
            x, y, words, ha=ha, va=va, fontsize=look["font"] + size * look["font"] / 8, color=look[ink],
            weight=weight, linespacing=1.25,
        )  # fmt: skip

    def arrow(self, *points, ink="soft", dashed=False) -> None:
        """Straight pieces through all points, with a head at the end."""
        colour, line = self.look[ink], "--" if dashed else "-"
        for a, b in zip(points[:-2], points[1:-1], strict=True):
            self.axis.plot(*zip(a, b, strict=True), color=colour, linewidth=1.3, linestyle=line)
        style = {"arrowstyle": "-|>", "color": colour, "shrinkA": 0, "shrinkB": 0, "linewidth": 1.3}
        self.axis.annotate("", points[-1], points[-2], arrowprops=style | {"linestyle": line})

    def save(self, path: Path) -> bool:
        return _save(self.figure, path, self.look)


def training_figure(numbers: Numbers, path: Path, look: dict = PRINT) -> bool:
    """How the teacher trains Kabir, and what Kabir-Base does not get. It holds no measured value."""
    b = Board(look, 3.35)
    b.box(1, 18, 17, 11, "Messages", "LoCoMo, with\nevidence marks")
    b.box(28, 34, 20, 10, "Teacher", "DeBERTa-v3-base\ntrained first, then frozen", "teacher")
    b.box(28, 18.5, 20, 10, "Kabir", "MiniLM, 6 layers", "kabir")
    b.box(28, 2, 20, 10, "Kabir-Base", "the same MiniLM\nand the same seed", "kabir_base")
    b.box(60, 32, 20, 10, "Distillation loss", "Kabir against the\nsoft scores, T = 2")
    b.box(60, 18.5, 20, 10, "Label loss", "Kabir against the\nevidence marks")
    b.box(60, 2, 20, 10, "Label loss", "Kabir-Base against\nthe evidence marks")
    b.box(87, 23.5, 12, 13, "Sum", "half of each\nalpha = 0.5")
    b.arrow((18, 26), (23, 26), (23, 39), (28, 39))
    b.arrow((18, 23.5), (28, 23.5))
    b.arrow((18, 21), (23, 21), (23, 7), (28, 7))
    b.arrow((48, 40), (60, 40), ink="teacher")
    b.text(54, 41.7, "soft scores", size=-0.7)
    b.arrow((48, 26.5), (54, 26.5), (54, 34.5), (60, 34.5), ink="kabir")
    b.arrow((48, 23.5), (60, 23.5), ink="kabir")
    b.arrow((48, 7), (60, 7), ink="kabir_base")
    b.arrow((80, 37), (83.5, 37), (83.5, 32.5), (87, 32.5))
    b.arrow((80, 23.5), (83.5, 23.5), (83.5, 27.5), (87, 27.5))
    b.arrow((93, 23.5), (93, 15), (38, 15), (38, 18.5), ink="kabir")
    b.text(84, 16.3, "changes only Kabir", size=-0.7)
    b.text(81.5, 7, "changes only\nKabir-Base", size=-0.7, ha="left")
    return b.save(path)


def system_figure(numbers: Numbers, path: Path, look: dict = PRINT) -> bool:
    """The path of a message and of a question. Dashed: only in demo mode. It holds no measured value."""
    b = Board(look, 3.3)
    b.box(1, 31, 15, 9, "New message")
    b.box(23, 31, 17, 9, "Kabir", "worth remembering?", "kabir")
    b.box(23, 17, 17, 7, "Not stored", "only a hash is logged")
    b.box(47, 31, 20, 9, "Relation decision", "to similar memories", dashed=True)
    b.box(74, 27, 25, 16, "Versioned memory", "start date, end date,\nsources, links;\nclosed, not deleted")
    b.box(74, 11, 25, 9, "Archive", "old and unused; can be restored")
    b.box(1, 1, 15, 9, "Question", "now, or on a date")
    b.box(23, 1, 17, 9, "Search", "valid at that time")
    b.box(47, 1, 20, 9, "Language model", "local; writes\nthe answer")
    b.box(74, 1, 25, 7, "Answer", "with the memories used")
    b.arrow((16, 35.5), (23, 35.5))
    b.arrow((40, 35.5), (47, 35.5))
    b.text(43.5, 37.3, "yes", size=-0.7)
    b.arrow((31.5, 31), (31.5, 24))
    b.text(33.6, 27.5, "no", size=-0.7)
    b.arrow((67, 35.5), (74, 35.5))
    b.arrow((86.5, 27), (86.5, 20))
    b.arrow((16, 5.5), (23, 5.5))
    b.arrow((40, 5.5), (47, 5.5))
    b.arrow((67, 4.5), (74, 4.5))
    b.arrow((74, 29), (57, 29), (57, 13.5), (31.5, 13.5), (31.5, 10))
    b.text(44, 15, "memories", size=-0.7)
    words = "Dashed: not trained yet, shown only in demo mode. Every change is written to a hash-chained log."
    b.text(1, 44, words, size=-0.7, ha="left", ink="soft")  # fmt: skip
    return b.save(path)


FIGURES = {
    "training": (training_figure, "How the teacher trains Kabir. Kabir-Base never sees the teacher."),
    "system": (system_figure, "Path of a message (top) and of a question (bottom)."),
    "test": (test_figure, "PR-AUC on the two test conversations, with every seed."),
    "curves": (
        curves_figure,
        "Training of the three models. Several lines of one colour are different seeds.",
    ),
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
