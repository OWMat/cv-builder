"""Command-line interface: `uv run cv --help`."""

from pathlib import Path

import typer
from pydantic import ValidationError

from cvbuilder import grounding, privacy, render, store
from cvbuilder.models import FactBase
from cvbuilder.spec import CvSpec

app = typer.Typer(help="Keep a work log and fact base, build tailored one-page CVs.")


@app.callback()
def main() -> None:
    """cv-builder command-line tool."""


@app.command()
def validate(path: Path | None = None) -> None:
    """Check that the fact base matches the schema."""
    target = path or store.data_dir() / "facts.yaml"
    try:
        facts = store.load_facts(target)
    except ValidationError as error:
        typer.secho(f"{target} is invalid:\n{error}", fg="red", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(
        f"{target}: valid. {len(facts.entries())} entries, "
        f"{len(facts.achievements())} achievements, {len(facts.open_questions)} open questions."
    )


def _load_checked(spec_path: Path) -> tuple[CvSpec, FactBase, Path]:
    """Load a spec with its fact base; stop when a claim is not backed by a fact."""
    try:
        folder = store.data_dir_of(spec_path)
        spec, facts = store.load_spec(spec_path), store.load_facts(folder / "facts.yaml")
    except (ValidationError, FileNotFoundError) as error:
        typer.secho(f"{spec_path}: {error}", fg="red", err=True)
        raise typer.Exit(code=1) from error
    if problems := grounding.check(spec, facts):
        typer.secho(f"{spec_path}: not backed by the fact base", fg="red", err=True)
        for problem in problems:
            typer.echo(f"  {problem}", err=True)
        raise typer.Exit(code=1)
    return spec, facts, folder


@app.command()
def check(spec_path: Path) -> None:
    """Check that every claim in a CV spec is backed by the fact base."""
    _load_checked(spec_path)
    typer.echo(f"{spec_path}: sources, numbers, tools and skills all match the fact base.")


@app.command()
def build(spec_path: Path, png: bool = False) -> None:
    """Check a CV spec and build its one-page PDF (--png adds an image)."""
    spec, facts, folder = _load_checked(spec_path)
    try:
        pdf = render.render_pdf(spec, facts)
    except render.PageCountError as error:
        typer.secho(f"{spec_path}: {error}", fg="red", err=True)
        raise typer.Exit(code=1) from error
    target = folder / "output" / f"{spec_path.stem}.pdf"
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(pdf)
    if png:
        target.with_suffix(".png").write_bytes(render.render_png(spec, facts))
    typer.echo(f"Built {target} (1 page).")


@app.command("privacy-check")
def privacy_check() -> None:
    """Block a commit if staged files contain personal data (used by the pre-commit hook)."""
    terms = privacy.load_terms()
    if not terms:
        typer.echo("privacy-check: no personal data found, only structural checks run.")
    violations = privacy.check_staged(terms)
    if violations:
        typer.secho("Commit blocked: possible personal data in staged files.", fg="red", err=True)
        for violation in violations:
            typer.echo(f"  {violation.path}: {violation.reason}", err=True)
        raise typer.Exit(code=1)
    typer.echo("privacy-check: clean.")
