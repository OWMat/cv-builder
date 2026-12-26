"""Build a CV: read the Markdown and the design, and write the PDF next to them."""

from pathlib import Path

from cvbuilder import document
from cvbuilder.design import load_design
from cvbuilder.document import Block
from cvbuilder.render import Rendered, render

PHOTO = "photo.jpg"


def read_photo(path: Path) -> bytes | None:
    """The photo, when there is one."""
    return path.read_bytes() if path.exists() else None


def _write(path: Path, pdf: bytes, keep: bool) -> Path:
    if keep and path.exists():
        return path
    try:
        path.write_bytes(pdf)
    except PermissionError as error:
        raise ValueError(f"close “{path.name}” in your PDF reader, then try again") from error
    return path


def build(
    cv_path: Path, photo_path: Path | None = None, keep: bool = False
) -> tuple[Path, Rendered]:
    """Write the PDF, with the name a recruiter will see. With `keep`, a PDF that exists stays."""
    blocks = document.parse(cv_path.read_text(encoding="utf-8"))
    photo = read_photo(photo_path or cv_path.with_name(PHOTO))
    rendered = render(blocks, load_design(cv_path), photo)
    pdf_path = cv_path.with_name(f"{document.name_of(blocks)} - CV.pdf")
    return _write(pdf_path, rendered.pdf, keep), rendered


def build_letter(cv_path: Path, letter: str, keep: bool = False) -> tuple[Path, Rendered]:
    """Write a cover letter as a PDF, with the name, contact details and look of the CV."""
    blocks = document.parse(cv_path.read_text(encoding="utf-8"))
    first = next((n for n, block in enumerate(blocks) if block.kind == "section"), len(blocks))
    header = [block for block in blocks[:first] if block.kind in ("name", "text")]
    body = [
        Block("body", document.parse_inline(" ".join(paragraph.split())))
        for paragraph in letter.split("\n\n")
        if paragraph.strip()
    ]
    rendered = render([*header, *body], load_design(cv_path), kind="letter")
    pdf_path = cv_path.with_name(f"{document.name_of(blocks)} - Letter.pdf")
    return _write(pdf_path, rendered.pdf, keep), rendered
