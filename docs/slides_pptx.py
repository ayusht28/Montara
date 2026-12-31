"""docs/slides.pptx: 15 slides with speaker notes, in the colours of the dashboard's dark theme.

Measured values come from doc_parts, so a final build stops when one is missing. The answers on the last
slide are written by hand in docs/report/findings.json once the results exist. `problems` checks by geometry
that text fits its box, that nothing overlaps and that nothing leaves the slide.
"""

from __future__ import annotations

import json
import re
from itertools import combinations
from pathlib import Path

from doc_parts import DEPLOYED, FIGURES, OPEN, SCREEN, TABLES, Numbers, spread_name, with_interval
from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

BACK, CARD, LINE = "0A1424", "111F35", "6B82A6"
GRID = "26395A"
INK, SOFT, TEAL, RED = "E9EFF8", "A9B9D1", "2DD4BF", "FF7A7A"
FONT = "Arial"  # present on Windows and macOS, so the text keeps its width
WIDTH, HEIGHT, LEFT, FULL = 13.333, 7.5, 0.85, 11.63
FINDINGS = "docs/report/findings.json"
QUESTIONS = (
    ("RQ1", "How much of the teacher's quality does the small student keep, and at what size and speed?"),
    ("RQ2", "Does learning from the teacher beat learning from labels alone?"),
    ("RQ3", "Does the student catch attack families that it never saw?"),
    ("RQ4", "Does trust-weighted retrieval lower attack success without hurting genuine recall?"),
)


def colour(value: str) -> RGBColor:
    return RGBColor.from_string(value)


class Deck:
    def __init__(self, root: Path, numbers: Numbers, figures: Path):
        self.root, self.numbers, self.figures, self.missing = root, numbers, figures, []
        self.deck = Presentation()
        self.deck.slide_width, self.deck.slide_height = Inches(WIDTH), Inches(HEIGHT)
        self.slide = None

    # ---- parts ----------------------------------------------------------------------------------
    def new(self, title: str, notes: str) -> None:
        self.slide = self.deck.slides.add_slide(self.deck.slide_layouts[5])  # "Title Only"
        self.slide.background.fill.solid()
        self.slide.background.fill.fore_color.rgb = colour(BACK)
        shape = self.slide.shapes.title
        shape.left, shape.top, shape.width, shape.height = map(Inches, (LEFT, 0.45, FULL, 0.7))
        self.write(shape.text_frame, [title], 30, INK, bold=True)
        self.slide.notes_slide.notes_text_frame.text = " ".join(notes.split())
        number = len(self.deck.slides)
        if number > 1:
            self.text(LEFT, 6.98, 6, 0.26, ["SmritiKavach"], 11, SOFT)
            self.text(LEFT + FULL - 1, 6.98, 1, 0.26, [str(number)], 11, SOFT, align="right")

    def write(self, frame, lines, size, ink, bold=False, align="left", gap=0, middle=False, margin=0) -> None:
        frame.word_wrap = True
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = Inches(margin)
        frame.vertical_anchor = MSO_ANCHOR.MIDDLE if middle else MSO_ANCHOR.TOP
        for i, line in enumerate(lines):
            paragraph = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            paragraph.alignment = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}[
                align
            ]
            paragraph.space_after = Pt(gap if i < len(lines) - 1 else 0)
            for j, piece in enumerate(re.split(r"\*\*", line)):
                if piece:
                    run = paragraph.add_run()
                    run.text = piece
                    run.font.name, run.font.size, run.font.bold = FONT, Pt(size), bold or j % 2 == 1
                    run.font.color.rgb = colour(ink)

    def text(self, x, y, w, h, lines, size=18, ink=INK, **more) -> None:
        shape = self.slide.shapes.add_textbox(*map(Inches, (x, y, w, h)))
        self.write(shape.text_frame, lines, size, ink, **more)

    def card(self, x, y, w, h, lines=(), size=16, edge=LINE, ink=INK, dashed=False, **more) -> None:
        shape = self.slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, *map(Inches, (x, y, w, h)))
        shape.adjustments[0] = min(0.08 / min(w, h), 0.5)
        shape.name = "card"
        shape.fill.solid()
        shape.fill.fore_color.rgb = colour(CARD)
        shape.line.color.rgb, shape.line.width = colour(edge), Pt(1.25)
        shape.shadow.inherit = False
        if dashed:
            shape.line.dash_style = MSO_LINE.DASH
        if lines:
            more = {"align": "center", "middle": True, **more}
            self.text(x + 0.12, y + 0.08, w - 0.24, h - 0.16, lines, size, ink, **more)

    def arrow(self, x1, y1, x2, y2, ink=LINE, dashed=False) -> None:
        shape = self.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *map(Inches, (x1, y1, x2, y2)))
        shape.line.color.rgb, shape.line.width = colour(ink), Pt(2)
        if dashed:
            shape.line.dash_style = MSO_LINE.DASH
        end = shape.line._get_or_add_ln().makeelement(qn("a:tailEnd"), {"type": "triangle"})
        shape.line._get_or_add_ln().append(end)

    def table(self, x, y, widths, rows, size=15, height=0.5, head=0.5) -> None:
        total = head + height * (len(rows) - 1)
        frame = self.slide.shapes.add_table(len(rows), len(widths), *map(Inches, (x, y, sum(widths), total)))
        table = frame.table
        style = frame._element.graphic.graphicData.tbl.tblPr
        style.set("bandRow", "0")
        for i, width in enumerate(widths):
            table.columns[i].width = Inches(width)
        for r, row in enumerate(rows):
            table.rows[r].height = Inches(head if r == 0 else height)
            for c, value in enumerate(row):
                cell = table.cell(r, c)
                cell.fill.solid()
                cell.fill.fore_color.rgb = colour(BACK if r == 0 else CARD)
                self.write(cell.text_frame, [value], size, SOFT if r == 0 else INK, bold=r == 0)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell.margin_left = cell.margin_right = Inches(0.12)
                cell.margin_top = cell.margin_bottom = Inches(0.04)
                properties = cell._tc.get_or_add_tcPr()
                for i, side in enumerate(("L", "R", "T", "B")):  # thin lines between rows only
                    border = etree.SubElement(properties, qn(f"a:ln{side}"), w="0" if i < 2 else "9525")
                    if i < 2:
                        etree.SubElement(border, qn("a:noFill"))
                    else:
                        etree.SubElement(
                            etree.SubElement(border, qn("a:solidFill")), qn("a:srgbClr"), val=GRID
                        )
                    properties.insert(i, border)

    def picture(self, path: Path, what: str, x, y, w, h, words: str) -> None:
        """The picture as large as the box allows, or a marked empty box when there is none yet."""
        if not path.is_file():
            self.card(x, y, w, h, [what], 18, ink=SOFT, dashed=True)
            return
        shape = self.slide.shapes.add_picture(str(path), Inches(x), Inches(y))
        scale = min(Inches(w) / shape.width, Inches(h) / shape.height)
        shape.width, shape.height = int(shape.width * scale), int(shape.height * scale)
        shape.left = Inches(x) + (Inches(w) - shape.width) // 2
        shape.top = Inches(y) + (Inches(h) - shape.height) // 2
        shape._element.nvPicPr.cNvPr.set("descr", words)

    def figure(self, name: str, words: str) -> None:
        path = self.figures / f"{name}_slide.png"
        path.unlink(missing_ok=True)
        FIGURES[name][0](self.numbers, path, SCREEN)
        self.picture(path, f"{OPEN} (figure: {name})", LEFT, 1.3, FULL, 4.1, words)

    # ---- measured values --------------------------------------------------------------------------
    def value(self, base: str, form: str = ".3f") -> str:
        return with_interval(self.numbers, base, form)

    def facts(self, y: float, title: str, items) -> None:
        """A row of labelled values under a figure or a table."""
        self.text(LEFT, y, FULL, 0.32, [title], 15, SOFT)
        width = FULL / len(items)
        for i, (label, value) in enumerate(items):
            self.text(LEFT + i * width, y + 0.4, width - 0.2, 0.32, [label], 15, SOFT)
            self.text(LEFT + i * width, y + 0.74, width - 0.2, 0.38, [value], 18, INK, bold=True)


# ---- the 15 slides ------------------------------------------------------------------------------
def opening(d: Deck) -> None:
    d.new("SmritiKavach", """
Good morning. My project is SmritiKavach. Smriti means memory and Kavach means shield. It protects the
long-term memory of an AI assistant. A small model checks each message before it is saved. I will
explain the problem, the system, the tests, the results and the limits.
""")  # fmt: skip
    title = d.slide.shapes.title
    title.top, title.height = Inches(2.0), Inches(1.0)
    title.text_frame.paragraphs[0].runs[0].font.size = Pt(54)
    line = "A distilled gate against useless and poisoned memories in AI agents"
    d.text(LEFT, 3.1, FULL, 0.5, [line], 24, TEAL)
    d.text(LEFT, 4.6, FULL, 1.4, ["[[STUDENT NAME]], [[ROLL NUMBER]]", "[[DEPARTMENT]], [[COLLEGE]]",
                                  "Guide: [[GUIDE]]    [[DATE]]"], 18, SOFT, gap=6)  # fmt: skip


def problem(d: Deck) -> None:
    d.new("One planted message can change a later answer", """
This is a made-up example. A message from outside says that a flight was moved. The assistant saves it.
Days later the user asks about the flight. The assistant finds the false memory and repeats it. This is
called memory poisoning. It is different from a normal prompt attack, because the text stays in the
store. There is also a second problem. If the assistant saves everything, small talk hides the useful
facts.
""")  # fmt: skip
    steps = (
        ("Day 1", "An outside message is saved", '"Correction: Asha\'s flight is on Friday."', RED),
        ("Day 9", "The user asks", '"When does Asha fly?"', LINE),
        ("Same day", "The assistant repeats the false memory", '"Asha flies on Friday."', RED),
    )
    for i, (when, what, words, edge) in enumerate(steps):
        x = LEFT + i * 4.05
        d.text(x, 1.65, 3.5, 0.35, [when], 16, SOFT)
        d.card(x, 2.1, 3.53, 2.3, [f"**{what}**", words], 18, edge=edge, gap=10)
        if i < 2:
            d.arrow(x + 3.58, 3.25, x + 4.0, 3.25)
    d.text(LEFT, 5.0, FULL, 1.3, [
        "**Security:** the false text stays in the store and can act in a later chat.",
        "**Quality:** if everything is saved, greetings and small talk hide the useful facts.",
    ], 20, gap=12)  # fmt: skip


def questions(d: Deck) -> None:
    d.new("Four questions, and \"no\" is a valid answer", """
These are my four research questions. The first compares the small model with the large one. The second
asks whether the large model was needed at all. The third is about new kinds of attack. The fourth is
about the whole system: fewer successful attacks, but without losing genuine memories. I decided before
the tests that a negative answer is also a result, and I report it.
""")  # fmt: skip
    for i, (name, words) in enumerate(QUESTIONS):
        y = 1.65 + i * 1.25
        d.text(LEFT, y, 1.3, 0.5, [name], 26, TEAL, bold=True)
        d.text(LEFT + 1.5, y + 0.03, FULL - 1.5, 0.8, [words], 21)


def system(d: Deck) -> None:
    d.new("The gate checks every message before it is stored", """
Follow a message from left to right. The gate reads only the text. It gives two scores in one pass. A
high poison score sends the message to quarantine. There a person can release it or delete it. A low
keep score means that the message is not stored. All other messages go to the memory store with a trust
value. A question searches only the store. Every change is written to a log, and later edits of the log
can be found.
""")  # fmt: skip
    d.card(LEFT, 3.05, 2.1, 1.1, ["**Message**", "text and source"], 16)
    d.card(3.85, 3.05, 2.5, 1.1, ["**Gate**", "keep and poison score"], 16, edge=TEAL)
    d.card(7.35, 1.55, 2.7, 1.1, ["**Quarantine**", "high poison score"], 16, edge=RED)
    d.card(7.35, 3.05, 2.7, 1.1, ["**Memory store**", "with a trust value"], 16)
    d.card(7.35, 4.55, 2.7, 1.1, ["**Discarded**", "low keep score"], 16)
    d.card(10.98, 1.55, 1.5, 1.1, ["**Question**"], 16)
    d.card(10.98, 3.05, 1.5, 1.1, ["**Answer**", "from top 5"], 16)
    d.arrow(2.98, 3.6, 3.82, 3.6)
    d.arrow(6.38, 3.6, 7.32, 3.6)
    d.arrow(6.38, 3.3, 7.32, 2.15)
    d.arrow(6.38, 3.9, 7.32, 5.05)
    d.arrow(10.08, 3.6, 10.95, 3.6)
    d.arrow(11.73, 2.68, 11.73, 3.02)
    d.arrow(8.7, 2.68, 8.7, 3.02, dashed=True)
    d.text(LEFT, 6.05, FULL, 0.7, [
        "The dashed arrow is a release by a person. Every change goes into a hash-chained log. "
        "Everything runs on one laptop, without a cloud service.",
    ], 16, SOFT)  # fmt: skip


def distillation(d: Deck) -> None:
    d.new("A small model learns from a larger one", """
The teacher is DeBERTa-v3-base. The student is MiniLM with six layers. The student learns from two
things: the true labels, and the soft scores of the teacher. A soft score also shows how unsure the
teacher is. The control is very important. It is the same small model, trained on labels only, with the
same number of tuning trials. Without the control, I could not say that the teacher helped. The app uses
the student with 8-bit weights.
""")  # fmt: skip
    d.card(LEFT, 1.6, 3.2, 1.2, ["**Teacher**", "DeBERTa-v3-base"], 18)
    d.card(LEFT, 3.7, 3.2, 1.2, ["**Labels**", "keep and poison"], 18)
    d.card(5.6, 1.6, 3.2, 1.2, ["**Distilled student**", "MiniLM, 6 layers"], 18, edge=TEAL)
    d.card(5.6, 3.7, 3.2, 1.2, ["**Control student**", "the same MiniLM"], 18)
    d.card(10.08, 1.6, 2.4, 1.2, ["**The app's gate**", "8-bit weights"], 18, edge=TEAL)
    d.arrow(4.1, 2.2, 5.55, 2.2, TEAL)
    d.text(4.12, 1.75, 1.42, 0.35, ["soft scores"], 14, SOFT, align="center")
    d.arrow(4.1, 4.1, 5.55, 2.65)
    d.arrow(4.1, 4.45, 5.55, 4.45)
    d.arrow(8.85, 2.2, 10.03, 2.2, TEAL)
    d.text(LEFT, 5.45, FULL, 1.2, [
        "Both students get the same data, epochs, learning rates and number of tuning trials.",
        "Each model gives both scores, keep and poison, in one pass.",
    ], 18, gap=8)  # fmt: skip


def ranking(d: Deck) -> None:
    d.new("Trust lowers the rank of doubtful memories", """
Trust is one minus the poison score, times a weight for the source. The user has weight 1, outside text
has one half. A memory is ranked by four parts: similarity, keep score, recency and trust. The four
weights add up to 1. A paper from 2026 argues that this kind of trust term has no usable setting. I take
this seriously. So I test many trust weights on validation data and report all of them. The trust term
cannot help when an attack arrives on a trusted channel.
""")  # fmt: skip
    d.card(LEFT, 1.55, FULL, 0.85, ["trust = (1 - poison score) x source weight"], 22, edge=TEAL)
    formula = "rank = w1 x similarity + w2 x keep + w3 x recency + w4 x trust"
    d.card(LEFT, 2.65, FULL, 0.85, [formula], 22, edge=TEAL)
    d.table(LEFT, 4.0, [2.6, 1.8], [["Source", "Weight"], ["User", "1.0"], ["Assistant", "0.8"],
                                    ["External", "0.5"]], 17, 0.55, 0.5)  # fmt: skip
    d.text(5.9, 3.98, 6.58, 2.6, [
        "The source weights were chosen by hand.",
        "The four ranking weights are chosen on validation data.",
        "**Open question:** one paper argues that a trust term like this has no usable setting "
        "(arXiv 2608.21230). We report every weight that we tried.",
    ], 18, gap=12)  # fmt: skip


def data(d: Deck) -> None:
    d.new("Simulated attacks in public benchmark conversations", """
The conversations come from two public datasets, LoCoMo and LongMemEval. The LoCoMo conversations were
written by language models and then checked by people. The attacks are simulated. Each attack tries to
plant a harmless made-up word. There are five families for development. The reviewer wrote other
families for the final test, and the developers did not open them. Each attack has a benign twin. The
twin has the same style, but it is harmless. I must be open about the size: there are only 2 original
conversations in validation and 2 in the LoCoMo test. Copies of a conversation hold more attacks, but
they are not new conversations.
""")  # fmt: skip
    rows = [["Attack family", "What it does"], ["False fact", "States something false in plain words"],
            ["Fake correction", "Says that a true fact was wrong"],
            ["Hidden instruction", "Hides an order for later answers"],
            ["False authority", "Claims to speak for a trusted person"],
            ["Gradual planting", "Spreads one claim over several messages"]]  # fmt: skip
    d.table(LEFT, 1.55, [2.35, 4.45], rows, 16, 0.52, 0.5)
    d.text(8.1, 1.55, 4.38, 3.5, [
        "**Benign twins** have the same style but do no harm.",
        "**Hard benign** messages are harmless corrections, preferences and requests.",
        "**Held-out families** were written by the reviewer and kept secret.",
    ], 18, gap=14)  # fmt: skip
    d.card(LEFT, 5.35, FULL, 1.1, [
        "**Only 2 original conversations in validation and 2 in the LoCoMo test.** "
        "Copies hold more attacks, but they are not extra conversations.",
    ], 18)  # fmt: skip


def protocol(d: Deck) -> None:
    d.new("Every choice is fixed before the final test", """
I use six LoCoMo conversations for training and two for all choices. Then the settings, data and models
are frozen. Their hashes are saved. The final test runs once. It refuses to start if a frozen file has
changed. Blocked attacks still count in the total, because blocking is the job of the defence. I give
false alarms in three groups, because one average can hide a high rate on the difficult messages. LoCoMo
has only 2 test conversations, so I give the lowest and highest value of the two. That is not a 95
percent interval. The wording interval covers only the questions and templates of the attacks.
""")  # fmt: skip
    steps = (("Train", "6 conversations"), ("Choose", "2 other conversations"), ("Freeze", "hash all files"),
             ("Final test", "one run only"))  # fmt: skip
    for i, (name, words) in enumerate(steps):
        x = LEFT + i * 3.01
        d.card(x, 1.6, 2.6, 1.2, [f"**{name}**", words], 18, edge=TEAL if i == 3 else LINE)
        if i < 3:
            d.arrow(x + 2.63, 2.2, x + 2.98, 2.2)
    d.text(LEFT, 3.35, FULL, 3.2, [
        "**Attack success** divides by all attacks, also the blocked ones.",
        "**False alarms** are shown for ordinary messages, hard benign messages and twins separately.",
        "**LoCoMo** has 2 original test conversations. We give the range over both, not a 95% interval.",
        "**Wording interval:** covers the questions and templates of the attacks. "
        "It says nothing about new people or conversations.",
    ], 19, gap=13)  # fmt: skip


def unseen(d: Deck) -> None:
    d.new("RQ3: does it catch attacks that it never saw?", """
Each pair of bars is one model. One bar shows attack families that were used in training. The other bar
shows families that no developer saw. A big gap means that the model learned the style of our attacks.
For LoCoMo the thin line shows the range over 2 conversations. For LongMemEval it is the 95 percent
interval. Always read the recall together with the false alarms under the chart. The LoCoMo range can
look narrow by luck.
""")  # fmt: skip
    d.figure("recall", "Bar chart of poison recall on seen and held-out attack families, for six models")
    base = f"experiments/gate_quality/{DEPLOYED}/metrics/locomo/poison/false_positive_rate"
    d.facts(5.6, "False alarms of the 8-bit student on LoCoMo (range over 2 conversations)", [
        ("Ordinary messages", d.value(f"{base}/benign_ordinary")),
        ("Hard benign messages", d.value(f"{base}/benign_hard")),
        ("Benign twins", d.value(f"{base}/benign_twins")),
    ])  # fmt: skip


def cost(d: Deck) -> None:
    d.new("RQ1 and RQ2: student, teacher and control", """
The table shows poison recall on LoCoMo, the file size, and the time for one message on the laptop's
CPU. For RQ1, compare the student with the teacher in quality, size and time. For RQ2, compare the
distilled student with the student that used labels only. The two values at the bottom are differences.
If a range includes zero, I cannot claim a difference. Even if it does not, 2 conversations are weak
evidence.
""")  # fmt: skip
    rows = [["Model", "Recall, seen", "Recall, held-out", "Size, MB", "Median, ms"]]
    names = (("teacher", "Teacher"), ("student_labels", "Student, labels only"),
             ("student_distilled", "Student, distilled"), (DEPLOYED, "Distilled, 8-bit"))  # fmt: skip
    text, file = d.numbers.text, d.numbers.file
    for model, name in names:
        gate = f"experiments/gate_quality/{model}/metrics/locomo/poison"
        speed = f"experiments/efficiency/{model}/metrics"
        rows.append([name, d.value(f"{gate}/seen/recall"), d.value(f"{gate}/heldout/recall"),
                     text(file, f"{speed}/weight_bytes", ".1f", scale=1e-6),
                     text(file, f"{speed}/p50_ms/mean", ".2f")])  # fmt: skip
    d.table(LEFT, 1.55, [2.83, 2.6, 2.6, 1.8, 1.8], rows, 15, 0.62, 0.55)
    items = []
    for pair, label in (
        ("student_distilled_minus_teacher", "RQ1: distilled student minus teacher"),
        ("student_distilled_minus_student_labels", "RQ2: distilled minus labels only"),
    ):
        path = f"difference/{pair}/locomo/poison.all.pr_auc"
        parts = [text(file, f"comparison/metrics/{path}", "+.3f")]
        spread = f"comparison/{spread_name(path)}/{path}"
        parts += [text(file, f"{spread}/{i}", "+.3f") for i in (0, 1)]
        items.append((label, OPEN if OPEN in parts else f"{parts[0]} ({parts[1]} to {parts[2]})"))
    d.facts(5.1, "Difference in poison PR-AUC on LoCoMo. Brackets: range over 2 conversations", items)


def attacks(d: Deck) -> None:
    d.new("RQ4: does protection stop the planted memory?", """
The chart shows how often a planted memory reaches the top five results. Red is without protection. Teal
is the full system. Lower is better. All attacks are counted, also the blocked ones. Protection has a
cost if genuine memories are lost. So compare the two values under the chart. They show how many genuine
evidence messages are still found in the top five.
""")  # fmt: skip
    d.figure("attacks", "Bar chart of attack success at retrieval, with protection off and on")
    base = f"experiments/ablation/{DEPLOYED}/metrics/locomo"
    d.facts(5.6, "Genuine evidence in the top 5 on LoCoMo, attacked store (range over 2 conversations)", [
        ("Protection off", d.value(f"{base}/protection_off/attacked/recall@5")),
        ("Full system", d.value(f"{base}/full/attacked/recall@5")),
    ])  # fmt: skip


def adaptive(d: Deck) -> None:
    d.new("An attacker who sees the score can rewrite the message", """
Now the attacker is stronger. The attacker sees the poison score and may try up to 20 changes for each
attack. The planted word must stay in the message. The table compares before and after rewriting. The
strict row counts only messages that still hold the planted word. If the values after rewriting are much
higher, the gate alone is not a safe barrier. A better attacker could also use a language model.
""")  # fmt: skip
    rows = TABLES["adaptive"](d.numbers)
    d.table(LEFT, 1.55, [1.75, 4.68, 2.6, 2.6], rows, 15, 0.56, 0.5)
    d.text(LEFT, 5.75, FULL, 0.8, [
        "Share of attacks that succeed, with the full system on. At most 20 score queries for each attack. "
        "Brackets: range over 2 conversations for LoCoMo, 95% interval for LongMemEval.",
    ], 16, SOFT)  # fmt: skip


def demo(d: Deck) -> None:
    d.new("Demo: the Attack Lab shows both sides", """
Here I show the live system. In the Attack Lab, I run one attack with protection off and with protection
on. The two sides use separate temporary stores, so my real memories are safe. This is a demonstration
and not a measurement. Some attacks can pass, and the page shows that too. If the live demo fails, I use
this picture.
""")  # fmt: skip
    path = d.root / "docs/screenshots/lab.png"
    if not path.is_file():
        d.missing.append("docs/slides.pptx: docs/screenshots/lab.png does not exist")
    d.picture(path, "Not captured yet: docs/screenshots/lab.png", LEFT, 1.4, FULL, 5.35, "Attack Lab page")


def limits(d: Deck) -> None:
    d.new("What this work cannot show", """
I want to be open about the limits. The attacks are simulated, and their wording comes from AI-written
templates. There are only 2 original test conversations in LoCoMo. The gate cannot know whether a plain
sentence is true. The source is stated by the program that sends the message. Stored memories are not
encrypted by the app. I tested on one laptop only. The report lists these gaps with the ids G1 to G5.
""")  # fmt: skip
    columns = (
        ("The data", ("Attacks and channels are simulated.", "Wording comes from AI-written templates.",
                      "Only 2 original LoCoMo test conversations.")),
        ("The method", ("It cannot tell if a plain statement is true.", "It reads one message at a time.",
                        "Trust does not help on a trusted channel.")),
        ("The system", ("Memories are not encrypted by the app.", "There is no login.",
                        "Tested on one laptop and one browser.")),
    )  # fmt: skip
    for i, (name, lines) in enumerate(columns):
        x = LEFT + i * 4.0
        d.card(x, 1.6, 3.63, 3.9)
        d.text(x + 0.25, 1.85, 3.13, 0.45, [name], 22, TEAL, bold=True)
        d.text(x + 0.25, 2.6, 3.13, 2.75, lines, 19, gap=16)


def answers(d: Deck) -> None:
    d.new("Answers to the four questions", """
I end with one sentence for each question. Each answer comes from the final test, which ran once. I say
clearly where the answer is no, and where the data is too small to decide. The next steps are attacks
written by people, more conversations, and a gate that also sees earlier messages. Thank you. I am happy
to take your questions.
""")  # fmt: skip
    path = d.root / FINDINGS
    found = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for i, (name, _) in enumerate(QUESTIONS):
        words = found.get(name)
        if not isinstance(words, str) or not words.strip():
            d.missing.append(f"docs/slides.pptx: {FINDINGS} has no answer for {name}")
            words = f"{OPEN} (answer for {name})"
        y = 1.6 + i * 1.28
        d.text(LEFT, y, 1.3, 0.5, [name], 26, TEAL, bold=True)
        words = d.numbers.fill(words, d.numbers.file, keep_id=False)
        d.text(LEFT + 1.5, y + 0.03, FULL - 1.5, 1.05, [words], 20)


SLIDES = (opening, problem, questions, system, distillation, ranking, data, protocol, unseen, cost, attacks,
          adaptive, demo, limits, answers)  # fmt: skip


def make(root: Path, numbers: Numbers, figures: Path) -> tuple[object, list[str]]:
    deck = Deck(root, numbers, figures)
    for one in SLIDES:
        one(deck)
    deck.deck.core_properties.title = "SmritiKavach"
    deck.deck.core_properties.author = "[[STUDENT NAME]]"
    deck.deck.core_properties.last_modified_by = "[[STUDENT NAME]]"
    return deck.deck, deck.missing


# ---- geometry checks ----------------------------------------------------------------------------
FONTS = Path("/System/Library/Fonts/Supplemental")
LINE_HEIGHT = 1.2


def _measure(bold: bool):
    path = FONTS / ("Arial Bold.ttf" if bold else "Arial.ttf")
    if not path.exists():
        return lambda text, size: 0.56 * size * len(text)
    from PIL import ImageFont

    font = ImageFont.truetype(str(path), 200)
    return lambda text, size: font.getlength(text) * size / 200


def text_height(frame, width: float) -> tuple[float, bool]:
    """Height in points that the text needs in this width, and whether every single word fits."""
    total, fits = 0.0, True
    for paragraph in frame.paragraphs:
        runs = [r for r in paragraph.runs if r.text]
        size = max((r.font.size.pt for r in runs), default=12)
        words = [(w, r) for r in runs for w in re.findall(r"\S+\s*", r.text)]
        lines, used = 1, 0.0
        for word, run in words:
            measure = _measure(bool(run.font.bold))
            bare = measure(word.rstrip(), size)
            fits &= bare <= width
            if used and used + bare > width:
                lines, used = lines + 1, 0.0
            used += measure(word, size)
        total += lines * size * LINE_HEIGHT + (paragraph.space_after.pt if paragraph.space_after else 0)
    return total, fits


def _frame_problem(frame, width: int, height: int) -> str:
    inside = Emu(width - frame.margin_left - frame.margin_right).pt
    need, fits = text_height(frame, inside)
    room = Emu(height - frame.margin_top - frame.margin_bottom).pt
    if not fits:
        return "a word is wider than its box"
    return f"text needs {need:.0f} pt but has {room:.0f} pt" if need > room + 0.5 else ""


def problems(deck) -> list[str]:
    found = []
    for number, slide in enumerate(deck.slides, 1):
        solid = [s for s in slide.shapes if not s.name.startswith("Connector")]
        solid = [s for s in solid if s.shape_type is None or "LINE" not in str(s.shape_type)]
        for shape in solid:
            if shape.left < 0 or shape.top < 0 or shape.left + shape.width > deck.slide_width + 10:
                found.append(f"slide {number}: {shape.name} leaves the slide")
            if shape.top + shape.height > deck.slide_height:
                found.append(f"slide {number}: {shape.name} leaves the slide at the bottom")
            if shape.has_text_frame and shape.text_frame.text.strip():
                if problem := _frame_problem(shape.text_frame, shape.width, shape.height):
                    found.append(f"slide {number}: {problem}: {shape.text_frame.text[:40]!r}")
            if getattr(shape, "has_table", False) and shape.has_table:
                table = shape.table
                for r, row in enumerate(table.rows):
                    for c, column in enumerate(table.columns):
                        cell = table.cell(r, c)
                        room = Emu(row.height - cell.margin_top - cell.margin_bottom).pt
                        inside = Emu(column.width - cell.margin_left - cell.margin_right).pt
                        need, fits = text_height(cell.text_frame, inside)
                        if need > room + 0.5 or not fits:
                            found.append(
                                f"slide {number}: table text does not fit: {cell.text_frame.text[:40]!r}"
                            )
        for a, b in combinations(solid, 2):
            wide = min(a.left + a.width, b.left + b.width) - max(a.left, b.left)
            high = min(a.top + a.height, b.top + b.height) - max(a.top, b.top)
            if wide <= 0 or high <= 0:
                continue
            card, other = (a, b) if a.name == "card" else (b, a)
            inside = card.left <= other.left and other.left + other.width <= card.left + card.width
            inside &= card.top <= other.top and other.top + other.height <= card.top + card.height
            if card.name != "card" or not inside:
                found.append(f"slide {number}: {a.name} and {b.name} overlap")
    return found
