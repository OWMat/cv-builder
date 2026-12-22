"""Command-line interface: `uv run cv --help`."""

from pathlib import Path
from typing import Annotated

import typer

from cvbuilder import document, facts, privacy, render

app = typer.Typer(help="Build a one-page CV from Markdown, and keep personal data private.")


def _fail(message: str) -> typer.Exit:
    typer.secho(message, fg="red", err=True)
    return typer.Exit(code=1)


def find_facts(cv_path: Path) -> Path:
    """The nearest facts.md in the folders above a CV."""
    for folder in cv_path.resolve().parents:
        if (folder / "facts.md").exists():
            return folder / "facts.md"
    raise FileNotFoundError(f"no facts.md found in the folders above {cv_path}")


@app.command()
def build(cv_path: Annotated[Path, typer.Argument()] = Path("personal/cv.md")) -> None:
    """Turn a CV into a one-page PDF (and image), and flag numbers that are not in the facts."""
    try:
        blocks = document.parse(cv_path.read_text(encoding="utf-8"))
        name = document.name_of(blocks)
        facts_text = find_facts(cv_path).read_text(encoding="utf-8")
        pdf, png = render.render(blocks)
    except (FileNotFoundError, ValueError) as error:
        raise _fail(f"{cv_path}: {error}") from error
    # The PDF gets the name a recruiter will see.
    pdf_path = cv_path.with_name(f"{name} - CV.pdf")
    pdf_path.write_bytes(pdf)
    cv_path.with_suffix(".png").write_bytes(png)
    typer.echo(f"Built {pdf_path}")
    if unknown := facts.unknown_numbers(blocks, facts_text):
        lines = [f"  {number} in: {text}" for number, text in unknown]
        raise _fail("\n".join(["Not in facts.md, so check before you send this CV:", *lines]))


@app.command("privacy-check")
def privacy_check(history: bool = False) -> None:
    """Find personal data in staged files, or in everything a push publishes (--history)."""
    terms = privacy.load_terms()
    if not terms:
        raise _fail("No search terms: list your name and employers in personal/privacy.txt.")
    found = privacy.check_history(terms) if history else privacy.check_staged(terms)
    if found:
        lines = [f"  {violation.path}: {violation.reason}" for violation in found]
        raise _fail("\n".join(["Blocked: possible personal data found.", *lines]))
    typer.echo(f"privacy-check: clean ({len(terms)} terms).")
