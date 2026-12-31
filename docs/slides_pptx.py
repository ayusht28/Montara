"""docs/slides.pptx: 15 slides with speaker notes, in the colours of the dashboard's dark theme.

Measured values, and the sentences that compare models, come from doc_parts, so a final build stops when one
is missing. `problems` checks by geometry that text fits its box, that nothing overlaps and that nothing
leaves the slide.
"""

from __future__ import annotations

import re
from itertools import combinations
from pathlib import Path

from doc_parts import FIGURES, OPEN, SCREEN, SENTENCES, TABLES, Numbers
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
INK, SOFT, TEAL = "E9EFF8", "A9B9D1", "2DD4BF"
FONT = "Arial"  # present on Windows and macOS, so the text keeps its width
WIDTH, HEIGHT, LEFT, FULL = 13.333, 7.5, 0.85, 11.63
QUESTIONS = (
    ("RQ1", "How much of the teacher's quality does the small student keep, and at what size and speed?",
     "Studied"),
    ("RQ2", "Does learning from the teacher beat learning from labels alone?", "Studied"),
    ("RQ3", "Does a learned relation decision give fewer outdated answers than simple rules?", "Partly"),
    ("RQ4", "What does each part of the memory add?", "Partly"),
)  # fmt: skip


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
            self.text(LEFT, 6.98, 6, 0.26, ["Montara"], 11, SOFT)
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

    def figure(self, name: str, words: str, y: float, h: float) -> None:
        path = self.figures / f"{name}_slide.png"
        path.unlink(missing_ok=True)
        FIGURES[name][0](self.numbers, path, SCREEN)
        self.picture(path, f"{OPEN} (figure: {name})", LEFT, y, FULL, h, words)

    def sentence(self, name: str) -> str:
        """A sentence that doc_parts chooses from the results."""
        words = SENTENCES[name](self.numbers, self.numbers.file)
        if words is None:
            self.missing.append(f"docs/slides.pptx: no results for the sentence {name}")
        return words or f"{OPEN} (sentence: {name})"


# ---- the slides ---------------------------------------------------------------------------------
def opening(d: Deck) -> None:
    d.new("Montara", """
Good morning. My project is Montara. Its idea in one line: facts change, and Montara keeps up. It is about the
long-term memory of an AI assistant. I trained a small model that decides which messages are worth
remembering, and I built a memory with dates for facts that change. I will explain the problem, the
method, the results and the limits.
""")  # fmt: skip
    title = d.slide.shapes.title
    title.top, title.height = Inches(2.0), Inches(1.0)
    title.text_frame.paragraphs[0].runs[0].font.size = Pt(54)
    line = "Distilled memory lifecycle management for AI agents"
    d.text(LEFT, 3.1, FULL, 0.5, [line], 24, TEAL)
    d.text(LEFT, 4.6, FULL, 1.4, ["[[STUDENT NAME]], [[ROLL NUMBER]]", "B.Tech, [[DEPARTMENT]], [[COLLEGE]]",
                                  "Guide: [[GUIDE]]    [[DATE]]"], 18, SOFT, gap=6)  # fmt: skip


def problem(d: Deck) -> None:
    d.new("An assistant saves too much, and facts change", """
This is a made-up example. In March the user says that he lives in Pune. In June he moves to Mumbai. If
both notes stay in the memory without dates, the assistant may answer with the old city. There is also a
simpler problem. If everything is saved, greetings and small talk hide the useful facts. So the assistant
must decide what to remember, and it must handle changes.
""")  # fmt: skip
    steps = (
        ("1 March", "The user says", '"I live in Pune."', LINE),
        ("10 June", "The user says", '"I have moved to Mumbai."', LINE),
        ("Today", "Which city is the answer?", "Both notes are in the memory.", TEAL),
    )
    for i, (when, what, words, edge) in enumerate(steps):
        x = LEFT + i * 4.05
        d.text(x, 1.65, 3.5, 0.35, [when], 16, SOFT)
        d.card(x, 2.1, 3.53, 2.0, [f"**{what}**", words], 18, edge=edge, gap=10)
        if i < 2:
            d.arrow(x + 3.58, 3.1, x + 4.0, 3.1)
    d.text(LEFT, 4.8, FULL, 1.5, [
        "**Too much is saved:** greetings and small talk hide the useful facts.",
        "**Facts change:** an old value must not be used as if it were still true.",
        "**Large models are heavy:** this work is needed for every single message.",
    ], 20, gap=10)  # fmt: skip


def questions(d: Deck) -> None:
    d.new("Two questions are studied, two stay open", """
These are my research questions. The first two are about the trained model. How good is the small student
compared with its teacher, and did the teacher help at all? The other two are about the whole memory.
They need a second trained model, which is not available yet. So I leave them open and do not guess. A
negative answer is also a valid result.
""")  # fmt: skip
    for i, (name, words, state) in enumerate(QUESTIONS):
        y = 1.6 + i * 1.25
        d.text(LEFT, y, 1.3, 0.5, [name], 26, TEAL if state == "Studied" else SOFT, bold=True)
        d.text(LEFT + 1.5, y + 0.03, 8.2, 0.85, [words], 20)
        d.text(LEFT + 10.0, y + 0.03, 1.6, 0.4, [state], 18, SOFT, align="right")


def system(d: Deck) -> None:
    d.new("Every message passes Kabir before it is stored", """
Follow the upper row. A message arrives, and Kabir gives it a score. If the score is too low, the message
is not stored. Then the memory compares it with similar facts and stores, merges, links or replaces. The
lower row is a question. It searches only what is true at the asked time.
The answer
comes from a rule or quotes the user's own words. A local language model helps to read unknown wording
and answers only open requests, with a warning. A simple rule compares the facts. I also trained a model for this step, but it misses
short chat messages, so the application does not use it.
""")  # fmt: skip
    d.figure("system", "Path of a message and of a question through the system", 1.35, 4.35)
    d.text(LEFT, 5.95, FULL, 0.75, [
        "A simple rule makes the relation decision. The trained relation model did not pass the review. "
        "Everything runs on one laptop.",
    ], 17, SOFT)  # fmt: skip


def distillation(d: Deck) -> None:
    d.new("The teacher helps to train Kabir, but not Kabir-Base", """
This is the heart of the project. The teacher is DeBERTa version 3 base, fine-tuned on the labels. It gives
each training message a soft score. Kabir learns from two things, the soft scores and the labels. Kabir is
a fine-tuned open model, MiniLM with six layers. I did not build it from zero. Kabir-Base is the same
model, but it sees only the labels. The teacher stays frozen while the students learn.
""")  # fmt: skip
    d.figure("training", "The teacher gives soft scores to Kabir; Kabir-Base uses labels only", 1.35, 4.5)
    d.text(LEFT, 6.05, FULL, 0.7, [
        "Loss of Kabir: half distillation loss, half label loss. The temperature is 2. "
        "Both values were not tuned and were saved before any student was trained.",
    ], 17, SOFT)  # fmt: skip


def fair(d: Deck) -> None:
    d.new("The two students differ only by the teacher", """
Without Kabir-Base I could say only that a small model works. I could not say that the teacher was the
reason. So both students get the same messages in the same order, with the same seeds, epochs and
settings. I also checked that the distillation is real. The soft scores are finite and belong to the right
messages. The distillation loss falls. The teacher does not change. And with alpha zero, the code gives
the labels-only model.
""")  # fmt: skip
    rows = [["", "Kabir", "Kabir-Base"], ["Starting model", "MiniLM, 6 layers", "MiniLM, 6 layers"],
            ["Messages and order", "same", "same"], ["Seeds", "0, 1, 2", "0, 1, 2"],
            ["Epochs, learning rate", "6, 0.00006", "6, 0.00006"],
            ["Soft scores of the teacher", "**yes**", "**no**"]]  # fmt: skip
    d.table(LEFT, 1.55, [2.9, 2.0, 2.0], rows, 16, 0.55, 0.5)
    d.text(8.25, 1.5, 4.23, 4.6, [
        "**Checks that the distillation is real**",
        "The teacher must first beat a simple word model.",
        "Soft scores are finite and belong to the right messages.",
        "The distillation loss falls.",
        "The teacher stays frozen.",
        "With alpha = 0 we get the labels-only model.",
    ], 18, gap=12)  # fmt: skip
    d.text(LEFT, 5.35, 6.9, 0.8, ["The teacher was trained once, with seed 0."], 17, SOFT)


def data(d: Deck) -> None:
    d.new("The labels come from a public dataset", """
The messages come from LoCoMo, a public set of ten long conversations. The dataset says which messages are
needed to answer its questions. These messages get label one. All others get label zero. That does not mean
that they are useless. No AI model gave these labels. I split by whole conversation, so no conversation is
in both training and test. Only two conversations are in the test, so I am careful with general claims.
""")  # fmt: skip
    d.table(LEFT, 1.55, [2.0, 2.4, 2.4, 4.83], TABLES["keep_data"](d.numbers), 17, 0.6, 0.55)
    d.text(LEFT, 4.4, FULL, 2.2, [
        "**Label 1:** a question of the dataset needs this message.",
        "**Label 0:** no question needs it. This does not mean that it is useless.",
        "**Split** by whole conversation. The same text is never in both training and test.",
        "**LoCoMo** was written by language-model agents and checked by people.",
    ], 19, gap=11)  # fmt: skip


def protocol(d: Deck) -> None:
    d.new("Every choice is fixed before the test", """
I train on six conversations and make all choices on two others. The best epoch, the calibration and the
limit come from there. Then I freeze the data, the settings and the models by their hashes. The test runs
once and refuses to run again. After the test I added intervals from the saved scores. They show how much
a difference depends on the choice of messages. They do not cover the choice of the two conversations.
""")  # fmt: skip
    steps = (("Train", "6 conversations"), ("Choose", "2 other conversations"), ("Freeze", "hash all files"),
             ("Test", "2 new ones, once"))  # fmt: skip
    for i, (name, words) in enumerate(steps):
        x = LEFT + i * 3.01
        d.card(x, 1.6, 2.6, 1.2, [f"**{name}**", words], 18, edge=TEAL if i == 3 else LINE)
        if i < 3:
            d.arrow(x + 2.63, 2.2, x + 2.98, 2.2)
    d.text(LEFT, 3.35, FULL, 3.0, [
        "**PR-AUC**, the main measure: how well the model ranks important messages first.",
        "**F1:** high only if few important messages are missed and few others are kept.",
        "**Agreement:** how often a student decides like the teacher.",
        "**Proven on this data** means: higher for every seed, by more than the spread over the seeds, "
        "with clear intervals for PR-AUC and F1.",
    ], 19, gap=13)  # fmt: skip


def result(d: Deck) -> None:
    d.new("RQ2: did the teacher help?", """
This is the main result, on two conversations that were not used in training. Each dot is one training
run. The upright lines are the means. Compare Kabir with Kabir-Base first, because this is the question of
the project. I read the sentence under the chart aloud. I add that both students were almost equal on
validation, so I do not claim that distillation is always better.
""")  # fmt: skip
    d.figure("test", "Test PR-AUC of the teacher, Kabir, Kabir-Base and the word model", 1.3, 3.6)
    d.text(LEFT, 5.1, FULL, 1.75, [d.sentence("rq2_short")], 20)


def quality(d: Deck) -> None:
    d.new("RQ1: quality of the four models", """
The table gives precision, recall, F1 and PR-AUC on the test. For the students you see the mean and the
standard deviation over the seeds. The teacher and the word model were trained once. The word model is
important. It is the simple alternative, and a neural model must be compared with it. Not clear does not
mean equal. It means that this test is too small to decide.
""")  # fmt: skip
    d.table(LEFT, 1.45, [3.63, 2.0, 2.0, 2.0, 2.0], TABLES["quality"](d.numbers), 16, 0.56, 0.5)
    d.text(LEFT, 4.45, FULL, 2.4, [d.sentence("rq1_short"), d.sentence("word_model")], 18, gap=12)


def cost(d: Deck) -> None:
    d.new("RQ1: size, speed and agreement with the teacher", """
Size and speed matter because the model runs for every message. The time is for one message on the CPU of
my laptop. P 50 is the median, and P 95 is the slow end. The second table shows how often a student decides
like the teacher. High agreement shows that Kabir learned from the teacher. It does not show that its
decisions are right.
""")  # fmt: skip
    d.table(LEFT, 1.45, [3.31, 2.08, 2.08, 2.08, 2.08], TABLES["cost"](d.numbers), 16, 0.52, 0.5)
    d.table(LEFT, 3.85, [3.63, 2.66, 2.67, 2.67], TABLES["agreement"](d.numbers), 16, 0.52, 0.5)
    d.text(LEFT, 5.75, FULL, 0.8, [d.sentence("rq1_ratio")], 20)


def versions(d: Deck) -> None:
    d.new("An old fact is closed, not deleted", """
Here is the example from the beginning in the memory. The message about Mumbai replaces the message about
Pune. The old memory gets an end date. Nothing is deleted. A normal question finds Mumbai, and a question
about April finds Pune. The user can undo this. In the application a simple rule recognises the change.
It knows only some wordings. The trained model for this step did not pass the review.
""")  # fmt: skip
    rows = [["Memory", "True from", "True until", "Status"],
            ["Lives in Pune", "1 March", "10 June", "closed"],
            ["Lives in Mumbai", "10 June", "still true", "active"]]  # fmt: skip
    d.table(LEFT, 1.55, [4.0, 2.5, 2.5, 2.63], rows, 18, 0.62, 0.55)
    d.card(LEFT, 3.75, 5.6, 1.0, ['"Where do I live?"', "finds Mumbai"], 18, edge=TEAL)
    d.card(6.88, 3.75, 5.6, 1.0, ['"Where did I live on 1 April?"', "finds Pune"], 18, edge=TEAL)
    d.text(LEFT, 5.15, FULL, 1.5, [
        "Also built and tested: merging, links, archive, undo, and a log that shows later edits.",
        "**Not available yet:** a trained model that recognises the change. "
        "This example works only in the marked demo mode.",
    ], 18, gap=10)  # fmt: skip


def demo(d: Deck) -> None:
    d.new("Demo: Kabir shows its score for each message", """
Now I show the live application. I send a fact, a short chat message and a question. For each message you
see the score from Kabir, the limit and the decision. Under the answer you see which memories were used.
This is a demonstration and not a measurement. The application uses the Kabir run that was best on
validation. I chose it before the test, and on the test it was the weakest of the three. I did not change
it. If the live demo fails, I use this picture.
""")  # fmt: skip
    path = d.root / "docs/screenshots/chat.png"
    if not path.is_file():
        d.missing.append("docs/slides.pptx: docs/screenshots/chat.png does not exist")
    d.picture(path, "Not captured yet: docs/screenshots/chat.png", LEFT, 1.4, FULL, 5.35, "Chat page")


def limits(d: Deck) -> None:
    d.new("What this work cannot show", """
I want to be open about the limits. The test has only two conversations. The labels come from the questions
of one dataset, so some useful messages count as not needed. There is only one teacher, and I did not tune
the settings. The relation model was tested only on pairs that we generated, and the application does not
use it. The chat passed only about half of the conversations of an independent reviewer.
The application was tested on one laptop. The report lists all gaps with their ids.
""")  # fmt: skip
    columns = (
        ("The data", ("Two test conversations.", "Labels follow the questions of one dataset.",
                      "Not real private chats.")),
        ("The experiment", ("One teacher, three seeds.", "Temperature and alpha were not tuned.",
                            "One message at a time, English only.")),
        ("The application", ("Relation by a rule. Its model learned from pairs we generated with AI help.",
                             "The chat fails on much new wording.",
                             "No encryption, no login, one laptop.")),
    )  # fmt: skip
    for i, (name, lines) in enumerate(columns):
        x = LEFT + i * 4.0
        d.card(x, 1.6, 3.63, 3.9)
        d.text(x + 0.25, 1.85, 3.13, 0.45, [name], 22, TEAL, bold=True)
        d.text(x + 0.25, 2.6, 3.13, 2.75, lines, 19, gap=16)


def answers(d: Deck) -> None:
    d.new("Answers and next steps", """
I end with the answers. The clearest practical result is that the small model is much smaller and faster
than its teacher. Whether the teacher was needed is less certain. For the relation decision the teacher did
not help, and on generated data Kabir was not better than "newest wins". Dated versions clearly helped with
questions about the past. The next step is training data with short chat messages.
Thank you. I am happy to take your questions.
""")  # fmt: skip
    lines = (
        ("RQ1", f"{d.sentence('rq1_ratio')} {d.sentence('rq1_short')}", TEAL, 1.4),
        ("RQ2", d.sentence("rq2_short"), TEAL, 3.05),
        ("RQ3, 4",
         "On generated data: better than the rule, not better than newest wins. "
         "Versions help with the past.", SOFT, 4.75),
        ("Next",
         "Train on short chat messages, and test on real conversations and LongMemEval.", SOFT, 5.75),
    )  # fmt: skip
    for name, words, ink, y in lines:
        d.text(LEFT, y, 1.5, 0.5, [name], 24, ink, bold=True)
        d.text(LEFT + 1.7, y + 0.03, FULL - 1.7, 1.55 if ink == TEAL else 0.8, [words], 19)


SLIDES = (opening, problem, questions, system, distillation, fair, data, protocol, result, quality, cost,
          versions, demo, limits, answers)  # fmt: skip


def make(root: Path, numbers: Numbers, figures: Path) -> tuple[object, list[str]]:
    deck = Deck(root, numbers, figures)
    for one in SLIDES:
        one(deck)
    deck.deck.core_properties.title = "Montara"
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
