"""Change one line of a CV, and leave the rest of the Markdown as it is.

A "line" is one heading, bullet or paragraph, also when it is wrapped in the file. Every change says
which text it expects to find, so an edit made in another program is never overwritten.
"""

import re
from dataclasses import dataclass

HEADINGS = {"#": "name", "##": "section", "###": "entry", "####": "role"}
HEADING = re.compile(r"(#{1,4})\s+(.*)")
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
MARKS = {kind: f"{mark} " for mark, kind in HEADINGS.items()} | {"bullet": "- ", "text": ""}
LEVELS = {"name": 1, "section": 2, "entry": 3, "role": 4, "bullet": 5, "text": 5}


class ChangedElsewhere(ValueError):
    """The file no longer has the line that the change was meant for."""


@dataclass(frozen=True)
class Line:
    """One heading, bullet or paragraph, with the file lines it takes up."""

    start: int
    end: int
    kind: str
    text: str


def read(markdown: str) -> list[Line]:
    """All lines of the CV. Text runs on until the next blank line, heading or bullet."""
    found: list[Line] = []
    continues = False
    # A comment is not on the CV, but it does take up lines in the file.
    markdown = COMMENT.sub(lambda comment: "\n" * comment[0].count("\n"), markdown)
    for number, raw in enumerate(markdown.splitlines()):
        text = raw.strip()
        if heading := HEADING.fullmatch(text):
            found.append(Line(number, number + 1, HEADINGS[heading[1]], heading[2]))
            continues = False
        elif text.startswith("- "):
            found.append(Line(number, number + 1, "bullet", text[2:].strip()))
            continues = True
        elif not text:
            continues = False
        elif continues:
            last = found[-1]
            found[-1] = Line(last.start, number + 1, last.kind, f"{last.text} {text}")
        else:
            found.append(Line(number, number + 1, "text", text))
            continues = True
    return found


def _find(markdown: str, start: int, text: str) -> int:
    """The position of a line in the list of lines."""
    for position, line in enumerate(read(markdown)):
        if line.start == start and line.text == text:
            return position
    raise ChangedElsewhere("this line was changed somewhere else, so the page was refreshed")


def _tidy(rows: list[str]) -> str:
    """Join the rows again, with at most one blank line in a row."""
    kept: list[str] = []
    for row in rows:
        if row.strip() or (kept and kept[-1].strip()):
            kept.append(row)
    return "\n".join(kept).strip("\n") + "\n"


def one_line(text: str) -> str:
    """Text without line breaks or double spaces."""
    return " ".join(text.split())


def replace(markdown: str, start: int, old: str, new: str) -> str:
    """Give a line another text. Its kind stays the same."""
    if not one_line(new):
        return remove(markdown, start, old)
    line = read(markdown)[_find(markdown, start, old)]
    rows = markdown.splitlines()
    rows[line.start : line.end] = [MARKS[line.kind] + one_line(new)]
    return "\n".join(rows) + "\n"


def remove(markdown: str, start: int, old: str) -> str:
    """Take a line out."""
    line = read(markdown)[_find(markdown, start, old)]
    rows = markdown.splitlines()
    del rows[line.start : line.end]
    return _tidy(rows)


def insert(markdown: str, start: int, old: str, kind: str, text: str) -> str:
    """Add a new line below another one."""
    if kind not in MARKS or kind == "name" or not one_line(text):
        raise ValueError("a new line needs a text")
    above = read(markdown)[_find(markdown, start, old)]
    rows = markdown.splitlines()
    new = [MARKS[kind] + one_line(text)]
    if (above.kind, kind) != ("bullet", "bullet"):
        new = ["", *new]
    if kind != "bullet":
        new = [*new, ""]
    rows[above.end : above.end] = new
    return _tidy(rows)


def move(markdown: str, start: int, old: str, step: int) -> str:
    """Swap a line with the one above (-1) or below (1). A heading takes its content along."""
    lines = read(markdown)
    first = _find(markdown, start, old)
    other = _neighbour(lines, first, step)
    if other is None:
        return markdown
    upper, lower = sorted((first, other))
    upper_end, lower_end = (lines[_last(lines, position)].end for position in (upper, lower))
    a, b = lines[upper].start, lines[lower].start
    rows = markdown.splitlines()
    rows[a:lower_end] = [*rows[b:lower_end], *rows[upper_end:b], *rows[a:upper_end]]
    return _tidy(rows)


def _last(lines: list[Line], position: int) -> int:
    """The last line that belongs to a heading; for other lines, the line itself."""
    level = LEVELS[lines[position].kind]
    while position + 1 < len(lines) and LEVELS[lines[position + 1].kind] > level:
        position += 1
    return position


def _neighbour(lines: list[Line], position: int, step: int) -> int | None:
    """The previous or next line of the same level, under the same heading."""
    level = LEVELS[lines[position].kind]
    other = _last(lines, position) + 1 if step > 0 else position - 1
    while step < 0 and other >= 0 and LEVELS[lines[other].kind] > level:
        other -= 1
    if 0 <= other < len(lines) and LEVELS[lines[other].kind] == level:
        return other
    return None
