"""Turn a parsed CV into a one-page PDF with Typst."""

import io
import json
import unicodedata
from dataclasses import asdict
from pathlib import Path

import typst
from pypdf import PdfReader

from cvbuilder.document import Block, name_of

TEMPLATE = Path(__file__).parents[2] / "templates" / "cv.typ"
# Tried from large to small, so a short CV fills the page and a long one still fits.
FONT_SIZES = (11.5, 11.25, 11.0, 10.75, 10.5, 10.25, 10.0, 9.75, 9.5)


class LayoutError(ValueError):
    """The CV does not fit on one page, or its text cannot be read back from the PDF."""


def _compile(blocks: list[Block], size: float, **options: str | float) -> bytes:
    data = {"name": name_of(blocks), "blocks": [asdict(block) for block in blocks]}
    return typst.compile(
        str(TEMPLATE),
        # Bundled fonts only, so the result is the same on every machine.
        font_paths=typst.Fonts(include_system_fonts=False),
        sys_inputs={"data": json.dumps(data), "size": str(size)},
        **options,
    )


def _squash(text: str) -> str:
    """Drop whitespace and undo ligatures, which differ between the source and the PDF."""
    return "".join(unicodedata.normalize("NFKC", text).split())


def missing_text(blocks: list[Block], pdf_text: str) -> list[str]:
    """Pieces of the CV that recruitment software could not read from the PDF."""
    readable = _squash(pdf_text)
    spans = [span.text for block in blocks for span in [*block.left, *block.right]]
    return [text for text in spans if _squash(text) not in readable]


def render(blocks: list[Block]) -> tuple[bytes, bytes]:
    """Return the CV as PDF and PNG, in the largest font size that fits on one page."""
    for size in FONT_SIZES:
        pdf = _compile(blocks, size)
        pages = PdfReader(io.BytesIO(pdf)).pages
        if len(pages) == 1:
            break
    else:
        raise LayoutError(f"the CV takes {len(pages)} pages at the smallest font size: cut text")
    if missing := missing_text(blocks, pages[0].extract_text()):
        raise LayoutError(f"not readable as text in the PDF: {'; '.join(missing)}")
    return pdf, _compile(blocks, size, format="png", ppi=144.0)
