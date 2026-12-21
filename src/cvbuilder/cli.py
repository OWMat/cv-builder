"""Command-line interface: `uv run cv --help`."""

from pathlib import Path

import typer
from pydantic import ValidationError

from cvbuilder import privacy, store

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
