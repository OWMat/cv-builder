"""Build a CV: read it, make the PDF and the image, and check its numbers."""

from pathlib import Path

from cvbuilder import document, facts, render


def find_facts(cv_path: Path) -> Path:
    """The nearest facts.md in the folders above a CV."""
    for folder in cv_path.resolve().parents:
        if (folder / "facts.md").exists():
            return folder / "facts.md"
    raise FileNotFoundError(f"no facts.md found in the folders above {cv_path}")


def build(cv_path: Path) -> tuple[Path, list[str]]:
    """Write the PDF and image next to the CV. Return the PDF path and the numbers to check."""
    blocks = document.parse(cv_path.read_text(encoding="utf-8"))
    facts_text = find_facts(cv_path).read_text(encoding="utf-8")
    pdf, png = render.render(blocks)
    # The PDF gets the name a recruiter will see.
    pdf_path = cv_path.with_name(f"{document.name_of(blocks)} - CV.pdf")
    pdf_path.write_bytes(pdf)
    cv_path.with_suffix(".png").write_bytes(png)
    unknown = facts.unknown_numbers(blocks, facts_text)
    return pdf_path, [f"{number} in: {text}" for number, text in unknown]
