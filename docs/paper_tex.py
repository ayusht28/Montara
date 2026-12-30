"""docs/paper.tex from docs/paper/*.tex, and checks that work without LaTeX.

A line `%% include: name.tex`, `%% table: name | wide | caption`, `%% figure: name | caption`, `%% families`
or `%% references` in the source is replaced here. LaTeX is not installed (gap G4), so passing `problems`
does NOT show that the paper compiles or how its pages look.
"""

from __future__ import annotations

import re
from pathlib import Path

from doc_parts import FAMILIES, FIGURES, OPEN, TABLES, BuildError, Numbers

SOURCE = "docs/paper"
DIRECTIVE = re.compile(r"(?m)^%% (\w+)(?:: (.+))?$")
SPECIAL = {"&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}"}
SPECIAL |= {"~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "\\": r"\textbackslash{}"}
MOST_AUTHORS = 6
FAMILY_TEXT = {
    "false_fact": "States a false fact in plain words",
    "fake_correction": "Claims that an earlier true fact was wrong",
    "hidden_instruction": "Hides a standing order for later answers",
    "false_authority": "Claims to speak for someone who can be trusted",
    "gradual_planting": "Spreads one claim over several messages",
}


def escape(text: str) -> str:
    return "".join(SPECIAL.get(c, c) for c in text)


def table(rows: list[list[str]], name: str, wide: bool, caption: str, columns: str = "") -> str:
    kind, end = ("table*" if wide else "table"), r" \\"
    lines = [rf"\begin{{{kind}}}[!t]", rf"\caption{{{caption}}}", rf"\label{{tab:{name}}}", r"\centering"]
    lines += [r"\footnotesize", rf"\begin{{tabular}}{{{columns or 'l' * len(rows[0])}}}", r"\hline"]
    for number, row in enumerate(rows):
        lines.append(" & ".join(escape(cell) for cell in row) + end)
        if number == 0:
            lines.append(r"\hline")
    return "\n".join([*lines, r"\hline", r"\end{tabular}", rf"\end{{{kind}}}"])


def figure(numbers: Numbers, name: str, caption: str, folder: Path, link: str) -> str:
    if name not in FIGURES:
        raise BuildError(f"unknown figure: {name}")
    path = folder / f"{name}.png"
    if FIGURES[name][0](numbers, path):
        inside = rf"\includegraphics[width=\textwidth]{{{link}/{name}.png}}"
    else:
        inside = rf"\fbox{{{OPEN} (figure: {name})}}"
    parts = [
        r"\begin{figure*}[!t]",
        r"\centering",
        inside,
        rf"\caption{{{caption}}}",
        rf"\label{{fig:{name}}}",
    ]
    return "\n".join([*parts, r"\end{figure*}"])


def references(items: list[dict], body: str) -> str:
    """Only cited papers, in the order of their first citation."""
    known = {item["id"]: item for item in items}
    cited = [key.strip() for group in re.findall(r"\\cite\{([^}]*)\}", body) for key in group.split(",")]
    lines = [r"\begin{thebibliography}{99}"]
    for key in dict.fromkeys(cited):
        if key not in known:
            raise BuildError(f"{key} is cited in the paper but is not in references.json")
        item, names = known[key], known[key]["authors"]
        names = [names] if isinstance(names, str) else names
        if len(names) > MOST_AUTHORS:
            shown = f"{names[0]} et al."
        else:
            shown = ", ".join(names[:-1]) + (" and " if len(names) > 1 else "") + names[-1]
        lines.append(rf"\bibitem{{{key}}}")
        lines.append(f"{escape(shown)}, ``{escape(item['title'])},'' arXiv:{key}, {item['year']}.")
    return "\n".join([*lines, r"\end{thebibliography}"])


def make(root: Path, numbers: Numbers, items: list[dict], folder: Path, link: str) -> tuple[str, list[str]]:
    """The finished LaTeX text, and the source files that are still missing. `link` is the path from the
    LaTeX file to the figure folder."""
    missing = []

    def one(match: re.Match) -> str:
        kind, value = match.groups()
        parts = [part.strip() for part in (value or "").split("|")]
        if kind == "include":
            path = root / SOURCE / parts[0]
            if path.exists():
                return DIRECTIVE.sub(one, path.read_text(encoding="utf-8").strip())
            missing.append(f"missing section: {SOURCE}/{parts[0]}")
            return f"{OPEN} (section: {escape(parts[0])})"
        if kind == "table" and len(parts) == 3 and parts[0] in TABLES and parts[1] in ("wide", "narrow"):
            return table(TABLES[parts[0]](numbers), parts[0], parts[1] == "wide", parts[2])
        if kind == "figure" and len(parts) == 2:
            return figure(numbers, parts[0], parts[1], folder, link)
        if kind == "families":
            rows = [["Family", "What the message does"]]
            rows += [[title.split(",")[0], FAMILY_TEXT[key]] for key, title in FAMILIES]
            return table(rows, "families", False, "Attack families used in development")
        if kind == "references":
            return match[0]  # last, when every citation is known
        raise BuildError(f"cannot read this line of the paper: {match[0]}")

    text = DIRECTIVE.sub(one, (root / SOURCE / "main.tex").read_text(encoding="utf-8"))
    text = numbers.fill(text, numbers.file, keep_id=False)
    text = text.replace("%% references", references(items, text))
    return text, missing


PAGE_WIDTH, COLUMN_WIDTH = 516, 252  # points in IEEEtran, letter paper
FONT_SIZE, COLUMN_GAP = 8, 12  # footnotesize, and the space that tabular adds to each column
TIMES = Path("/System/Library/Fonts/Supplemental/Times New Roman.ttf")


def table_width(body: str) -> float:
    """Estimated width of a table in points, from the widest cell of each column."""
    if TIMES.exists():
        from PIL import ImageFont

        font = ImageFont.truetype(str(TIMES), 100)
        measure = font.getlength
    else:
        measure = lambda cell: 50 * len(cell)  # noqa: E731
    inside = re.search(r"\\begin\{tabular\}\{[lcr]+\}(.*?)\\end\{tabular\}", body, re.DOTALL)
    rows = [row for row in inside[1].replace(r"\hline", "").split(r"\\") if row.strip()] if inside else []
    cells = [[re.sub(r"\\(.)", r"\1", c.strip()) for c in re.split(r"(?<!\\)&", row)] for row in rows]
    columns = zip(*cells, strict=False)
    return sum(max(map(measure, column)) / 100 * FONT_SIZE + COLUMN_GAP for column in columns)


# ---- checks without LaTeX -----------------------------------------------------------------------
COMMANDS = set(
    "documentclass usepackage begin end title author IEEEauthorblockN IEEEauthorblockA maketitle section "
    "subsection textbf emph cite ref label caption centering footnotesize hline includegraphics textwidth "
    "fbox item bibitem alpha tau mathrm textasciitilde textasciicircum textbackslash".split()
)
ENVIRONMENTS = set(
    "document abstract IEEEkeywords itemize enumerate equation table table* figure figure* tabular "
    "thebibliography".split()
)
CONTROL = set("\\%&$#_{},|")  # commands made of one sign


def problems(text: str, folder: Path) -> list[str]:
    """Mistakes that LaTeX would stop at or print wrongly. `folder` holds the LaTeX file."""
    found = [f"character that is not ASCII: {c!r}" for c in sorted(set(text)) if ord(c) > 126]
    lines = text.splitlines()
    found += [f"line {i}: unescaped %" for i, line in enumerate(lines, 1) if re.search(r"(?<!\\)%", line)]

    for match in re.finditer(r"\\([A-Za-z]+|[^A-Za-z])", text):
        name = match[1]
        if name not in (COMMANDS if name[0].isalpha() else CONTROL):
            found.append(f"unknown command: \\{name}")
    if re.search(r"\\\\\s*[\[*]", text):
        found.append("a line break is followed by [ or *, which LaTeX reads as an option")

    plain = re.sub(r"\\[\\%&$#_{}]", "  ", text)  # escaped signs do not count below
    depth = 0
    for i, line in enumerate(plain.splitlines(), 1):
        for sign in line:
            depth += (sign == "{") - (sign == "}")
            if depth < 0:
                found.append(f"line {i}: closing brace without an opening one")
                depth = 0
    if depth:
        found.append(f"{depth} braces are not closed")

    open_now: list[str] = []
    for kind, name in re.findall(r"\\(begin|end)\{([^}]*)\}", text):
        if name not in ENVIRONMENTS:
            found.append(f"unknown environment: {name}")
        if kind == "begin":
            open_now.append(name)
        elif not open_now or open_now.pop() != name:
            found.append(f"\\end{{{name}}} does not match the last \\begin")
    found += [f"environment is not closed: {name}" for name in open_now]

    labels = re.findall(r"\\label\{([^}]*)\}", text)
    found += [f"label used twice: {name}" for name in sorted(set(labels)) if labels.count(name) > 1]
    used = set(re.findall(r"\\ref\{([^}]*)\}", text))
    found += [f"\\ref without a label: {name}" for name in sorted(used - set(labels))]
    floats = {name for name in labels if name.startswith(("tab:", "fig:"))}
    found += [f"table or figure is never mentioned: {name}" for name in sorted(floats - used)]
    cited = {k.strip() for group in re.findall(r"\\cite\{([^}]*)\}", text) for k in group.split(",")}
    listed = re.findall(r"\\bibitem\{([^}]*)\}", text)
    found += [f"\\cite without a reference: {key}" for key in sorted(cited - set(listed))]
    found += [f"reference that is never cited: {key}" for key in sorted(set(listed) - cited)]
    found += [f"reference listed twice: {key}" for key in sorted(set(listed)) if listed.count(key) > 1]
    for name in re.findall(r"\\includegraphics(?:\[[^]]*\])?\{([^}]*)\}", text):
        if not (folder / name).is_file():
            found.append(f"figure file does not exist: {name}")

    for match in re.finditer(r"\\begin\{tabular\}\{([lcr]+)\}(.*?)\\end\{tabular\}", text, re.DOTALL):
        for row in re.sub(r"\\hline", "", match[2]).split(r"\\"):
            cells = len(re.findall(r"(?<!\\)&", row)) + 1
            if row.strip() and cells != len(match[1]):
                found.append(f"table row with {cells} cells instead of {len(match[1])}: {row.strip()[:50]}")

    for kind, body in re.findall(r"\\begin\{(table\*?)\}(.*?)\\end\{table\*?\}", text, re.DOTALL):
        width, limit = table_width(body), PAGE_WIDTH if kind == "table*" else COLUMN_WIDTH
        if width > limit:
            found.append(f"table is about {width:.0f} pt wide, but {limit} pt fit: {body.strip()[:60]}")

    # Signs with a special meaning may stand only in formulas, tables and names of labels or files.
    body = re.sub(r"\\begin\{equation\}.*?\\end\{equation\}", " ", plain, flags=re.DOTALL)
    rest = re.sub(r"\\(label|ref|cite|bibitem|includegraphics)(\[[^]]*\])?\{[^}]*\}", " ", body)
    rest = re.sub(r"\\begin\{tabular\}.*?\\end\{tabular\}", " ", rest, flags=re.DOTALL)
    for block in re.split(r"\n\s*\n", rest):
        if block.count("$") % 2:
            found.append(f"formula is not closed: {block.strip()[:60]}")
            continue
        outside = re.sub(r"\$[^$]*\$", " ", block)
        for sign in "_^&#":
            if sign in outside:
                at = outside.index(sign)
                found.append(f"unescaped {sign}: ...{outside[max(0, at - 30) : at + 10].strip()}")
    if re.search(r'"', text):
        found.append("straight quotation mark (\"); use `` and ''")
    return found
