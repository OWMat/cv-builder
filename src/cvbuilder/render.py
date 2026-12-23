"""Turn a parsed CV into a PDF with Typst, on one page when it fits."""

import io
import json
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path

import typst
from pypdf import PdfReader

from cvbuilder.document import Block, name_of

TEMPLATE = Path(__file__).parent / "assets" / "cv.typ"
# Tried from large to small, so a short CV fills the page and a long one still fits.
FONT_SIZES = (11.5, 11.25, 11.0, 10.75, 10.5, 10.25, 10.0, 9.75, 9.5)
LONG_CV_SIZE = 10.5  # with more than one page there is no reason to use small text


@dataclass(frozen=True)
class Rendered:
    """A finished CV, with things to know before sending it."""

    pdf: bytes
    pages: list[bytes]  # one PNG image per page
    warnings: list[str]


def _compile(blocks: list[Block], size: float, **options: str | float) -> bytes | list[bytes]:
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


def render(blocks: list[Block]) -> Rendered:
    """Make the CV in the largest font size that fits on one page, or on more pages if none does."""
    warnings = []
    for size in FONT_SIZES:
        pdf = _compile(blocks, size)
        pages = PdfReader(io.BytesIO(pdf)).pages
        if len(pages) == 1:
            break
    else:
        size = LONG_CV_SIZE
        pdf = _compile(blocks, size)
        pages = PdfReader(io.BytesIO(pdf)).pages
        warnings.append(f"Your CV is {len(pages)} pages. One page is usually stronger.")
    if missing := missing_text(blocks, "".join(page.extract_text() for page in pages)):
        warnings.append(f"Recruitment software cannot read: {'; '.join(missing)}")
    images = _compile(blocks, size, format="png", ppi=144.0)
    return Rendered(pdf, images if isinstance(images, list) else [images], warnings)
