"""Build a CV: read the Markdown and write the PDF next to it."""

from pathlib import Path

from cvbuilder import document
from cvbuilder.render import Rendered, render


def build(cv_path: Path) -> tuple[Path, Rendered]:
    """Write the PDF, with the name a recruiter will see."""
    blocks = document.parse(cv_path.read_text(encoding="utf-8"))
    rendered = render(blocks)
    pdf_path = cv_path.with_name(f"{document.name_of(blocks)} - CV.pdf")
    try:
        pdf_path.write_bytes(rendered.pdf)
    except PermissionError as error:
        raise ValueError(f"close “{pdf_path.name}” in your PDF reader, then try again") from error
    return pdf_path, rendered
