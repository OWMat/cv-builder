"""Read a CV written in Markdown.

Only what a CV needs is supported: headings, bullets, paragraphs, **bold**, *italic* and links.
In a heading, everything after `||` goes to the right side of the page, such as a date.
"""

import re
from dataclasses import dataclass, field

HEADINGS = {"#": "name", "##": "section", "###": "entry", "####": "role"}
HEADING = re.compile(r"(#{1,4})\s+(.*)")
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
INLINE = re.compile(r"\*\*(?P<bold>.+?)\*\*|\*(?P<italic>.+?)\*|\[(?P<label>.+?)\]\((?P<url>.+?)\)")


@dataclass(frozen=True)
class Span:
    """A piece of text with one style."""

    text: str
    bold: bool = False
    italic: bool = False
    url: str | None = None


@dataclass(frozen=True)
class Block:
    """A heading, bullet or paragraph."""

    kind: str
    left: list[Span]
    right: list[Span] = field(default_factory=list)

    @property
    def text(self) -> str:
        """The text without styles, with a space between the left and the right side."""
        sides = ("".join(span.text for span in side) for side in (self.left, self.right))
        return " ".join(side for side in sides if side)


def parse_inline(
    text: str, bold: bool = False, italic: bool = False, url: str | None = None
) -> list[Span]:
    """Split a line into styled pieces. Styles can be nested, such as a link in bold."""
    spans: list[Span] = []
    position = 0
    for match in INLINE.finditer(text):
        if before := text[position : match.start()]:
            spans.append(Span(before, bold, italic, url))
        if match["bold"]:
            spans += parse_inline(match["bold"], True, italic, url)
        elif match["italic"]:
            spans += parse_inline(match["italic"], bold, True, url)
        else:
            spans += parse_inline(match["label"], bold, italic, match["url"])
        position = match.end()
    if rest := text[position:]:
        spans.append(Span(rest, bold, italic, url))
    return spans


def _block(kind: str, text: str) -> Block:
    if kind in ("entry", "role"):
        left, _, right = text.partition("||")
        return Block(kind, parse_inline(left.strip()), parse_inline(right.strip()))
    return Block(kind, parse_inline(text))


def parse(markdown: str) -> list[Block]:
    """Turn Markdown into blocks. Text runs on until the next blank line, heading or bullet."""
    found: list[tuple[str, str]] = []
    continues = False
    for raw in COMMENT.sub("", markdown).splitlines():
        line = raw.strip()
        if heading := HEADING.fullmatch(line):
            found.append((HEADINGS[heading[1]], heading[2]))
            continues = False
        elif line.startswith("- "):
            found.append(("bullet", line[2:].strip()))
            continues = True
        elif not line:
            continues = False
        elif continues:
            kind, text = found[-1]
            found[-1] = (kind, f"{text} {line}")
        else:
            found.append(("text", line))
            continues = True
    return [_block(kind, text) for kind, text in found]


def name_of(blocks: list[Block]) -> str:
    """The name at the top of the CV."""
    names = [block.text for block in blocks if block.kind == "name"]
    if len(names) != 1:
        raise ValueError("a CV needs exactly one '# Name' heading")
    return names[0]
