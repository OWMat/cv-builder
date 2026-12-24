"""Turn a parsed CV into a PDF with Typst, on one page when it fits."""

import base64
import io
import json
import re
import unicodedata
from dataclasses import asdict, dataclass
from functools import cache
from pathlib import Path
from typing import Any

import typst
from pypdf import PdfReader

from cvbuilder.design import FONTS, Design
from cvbuilder.document import Block, Span, name_of

ASSETS = Path(__file__).parent / "assets"
# Letter size and space between lines, tried from large to small. So a short CV fills the page,
# and a long one still fits.
FONT_SIZES = (11.5, 11.25, 11.0, 10.75, 10.5, 10.25, 10.0, 9.75, 9.5)
LAYOUTS = ((11.5, 1.5), (11.5, 1.3), (11.5, 1.15), *((size, 1.0) for size in FONT_SIZES))
LONG_CV = (10.5, 1.0)  # with more than one page there is no reason to use small text
PAGE = (595.28, 841.89)  # the width and height of A4, in points
MARGIN = 43  # where the text starts at the top of a page, roughly

type Layout = tuple[float, float]


@dataclass(frozen=True)
class Place:
    """Where a line of the CV is on the page, as parts of its width and height."""

    line: int
    page: int
    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True)
class Rendered:
    """A finished CV, with things to know before sending it."""

    pdf: bytes
    pages: list[bytes]  # one PNG image per page
    places: list[Place]
    warnings: list[str]


@cache
def _fonts() -> typst.Fonts:
    """Bundled fonts only, so the result is the same on every machine."""
    return typst.Fonts(include_system_fonts=False, font_paths=[str(ASSETS / "fonts")])


def _as_text(photo: bytes) -> bytes:
    """A square photo inside an SVG: files that are handed to Typst have to be text."""
    link = f"data:image/jpeg;base64,{base64.b64encode(photo).decode()}"
    image = f'<image width="600" height="600" href="{link}"/>'
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="600" height="600">{image}</svg>'
    return svg.encode()


def _parts(spans: list[Span]) -> list[list[dict[str, Any]]]:
    """A contact line, split at every "|"."""
    parts: list[list[dict[str, Any]]] = [[]]
    for span in spans:
        for number, text in enumerate(span.text.split("|")):
            if number:
                parts.append([])
            if text.strip():
                parts[-1].append(
                    asdict(span) | {"text": text.strip() if "|" in span.text else text}
                )
    return [part for part in parts if part]


class _Sheet:
    """One CV in one design, ready to be laid out in any layout."""

    def __init__(self, blocks: list[Block], design: Design, photo: bytes | None, kind: str) -> None:
        rows = [
            asdict(block) | {"index": index, "text": block.text}
            for index, block in enumerate(blocks)
        ]
        first = next((n for n, block in enumerate(blocks) if block.kind == "section"), len(blocks))
        if kind == "letter":
            first = next((n for n, row in enumerate(rows) if row["kind"] == "body"), len(rows))
        head, body = rows[:first], rows[first:]
        contact = [row for row in head if row["kind"] != "name"]
        self.data = {
            "title": f"{name_of(blocks)} - {'Letter' if kind == 'letter' else 'CV'}",
            "name": next(row for row in rows if row["kind"] == "name"),
            "contact": [row | {"parts": _parts(blocks[row["index"]].left)} for row in contact],
            "blocks": [row for row in body if row["kind"] != "name"],
            "color": design.color,
            "font": FONTS[design.font],
            "photo": design.photo and photo is not None and kind != "letter",
        }
        templates = ASSETS / "templates"
        self.files = {
            "main": (templates / f"{kind}.typ").read_bytes(),
            "base.typ": (templates / "base.typ").read_bytes(),
        }
        if photo:
            self.files["photo.svg"] = _as_text(photo)

    def _options(self, layout: Layout) -> dict[str, Any]:
        size, air = layout
        data = json.dumps(self.data | {"size": size, "air": air})
        return {"font_paths": _fonts(), "sys_inputs": {"data": data}}

    def points(self, layout: Layout) -> list[dict[str, float]]:
        """The start and end of every line. This is much faster than making the PDF."""
        found = typst.query(self.files, "<place>", field="value", **self._options(layout))
        return json.loads(found)

    def compile(self, layout: Layout, **options: Any) -> list[bytes]:
        """The PDF, or an image per page."""
        made = typst.compile(self.files, **self._options(layout), **options)
        return made if isinstance(made, list) else [made]

    def fit(self) -> tuple[Layout, list[dict[str, float]]]:
        """The largest layout that fits on one page, or a normal one when none does."""
        for layout in LAYOUTS:
            points = self.points(layout)
            if max(point["page"] for point in points) == 1:
                return layout, points
        return LONG_CV, self.points(LONG_CV)


def _places(points: list[dict[str, float]]) -> list[Place]:
    """Pair the start and end of every line. A line can go on at the top of the next page."""
    places = []
    width, height = PAGE

    def add(point: dict[str, float], page: float, top: float, bottom: float) -> None:
        x, wide = point["x"] / width, point["width"] / width
        tall = (bottom - top) / height
        places.append(Place(int(point["line"]), int(page) - 1, x, top / height, wide, tall))

    starts: dict[float, dict[str, float]] = {}
    for point in points:
        start = starts.pop(point["line"], None)
        if start is None:
            starts[point["line"]] = point
        elif start["page"] == point["page"]:
            add(start, start["page"], start["y"], point["y"])
        else:
            add(start, start["page"], start["y"], height - MARGIN)
            add(point, point["page"], MARGIN, point["y"])
    return places


def _squash(text: str) -> str:
    """Drop whitespace and undo ligatures, which differ between the source and the PDF."""
    return "".join(unicodedata.normalize("NFKC", text).split())


def missing_text(blocks: list[Block], pdf_text: str) -> list[str]:
    """Pieces of the CV that recruitment software could not read from the PDF."""
    readable = _squash(pdf_text)
    spans = [span.text for block in blocks for span in [*block.left, *block.right]]
    # A template may show the "|" between contact details in another way.
    pieces = [piece.strip() for text in spans for piece in re.split(r"\|", text)]
    return [piece for piece in pieces if _squash(piece) not in readable]


def render(
    blocks: list[Block], design: Design | None = None, photo: bytes | None = None, kind: str = "cv"
) -> Rendered:
    """Make the CV in the largest font size that fits on one page, or on more pages if none does."""
    design = design or Design()
    sheet = _Sheet(blocks, design, photo, "letter" if kind == "letter" else design.template)
    layout, points = sheet.fit()
    [pdf] = sheet.compile(layout)
    pages = sheet.compile(layout, format="png", ppi=144.0)
    warnings = []
    if len(pages) > 1:
        what = "letter" if kind == "letter" else "CV"
        warnings.append(f"Your {what} is {len(pages)} pages. One page is usually stronger.")
    text = "".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)
    if missing := missing_text(blocks, text):
        warnings.append(f"Recruitment software cannot read: {'; '.join(missing)}")
    return Rendered(pdf, pages, _places(points), warnings)


def thumbnail(blocks: list[Block], design: Design, photo: bytes | None = None) -> bytes:
    """A small picture of the first page, to choose a template by."""
    sheet = _Sheet(blocks, design, photo, design.template)
    return sheet.compile(sheet.fit()[0], format="png", ppi=48.0)[0]


def draw(blocks: list[Block], design: Design) -> str:
    """The first page as an SVG picture."""
    sheet = _Sheet(blocks, design, None, design.template)
    return sheet.compile(sheet.fit()[0], format="svg")[0].decode()
