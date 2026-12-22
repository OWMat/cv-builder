"""Command-line interface: `uv run cv --help`."""

import webbrowser
from pathlib import Path
from typing import Annotated

import typer

from cvbuilder import privacy
from cvbuilder.build import build as build_cv
from cvbuilder.editor import Editor, Server

app = typer.Typer(help="Build a one-page CV from Markdown, and keep personal data private.")
CvPath = Annotated[Path, typer.Argument()]
DEFAULT_CV = Path("personal/cv.md")


def _fail(message: str) -> typer.Exit:
    typer.secho(message, fg="red", err=True)
    return typer.Exit(code=1)


@app.command()
def build(cv_path: CvPath = DEFAULT_CV) -> None:
    """Turn a CV into a one-page PDF (and image), and flag numbers that are not in the facts."""
    try:
        pdf_path, unknown = build_cv(cv_path)
    except (FileNotFoundError, ValueError) as error:
        raise _fail(f"{cv_path}: {error}") from error
    typer.echo(f"Built {pdf_path}")
    if unknown:
        lines = [f"  {line}" for line in unknown]
        raise _fail("\n".join(["Not in facts.md, so check before you send this CV:", *lines]))


@app.command()
def edit(cv_path: CvPath = DEFAULT_CV, port: int = 8377, browser: bool = True) -> None:
    """Improve a CV in the browser: pick or type a wording per line and see the page change."""
    if not cv_path.exists():
        raise _fail(f"{cv_path} does not exist")
    try:
        server = Server(Editor(cv_path), port)
    except OSError as error:
        raise _fail(f"Port {port} is in use. Is the editor already open?") from error
    url = f"http://127.0.0.1:{port}"
    typer.echo(f"Editing {cv_path} at {url} (stop with Ctrl+C)")
    if browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        typer.echo("Stopped.")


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
