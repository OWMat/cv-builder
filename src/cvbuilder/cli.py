"""Command-line interface: `uv run cv --help`."""

import typer

from cvbuilder import privacy

app = typer.Typer(help="Keep a work log and fact base, build tailored one-page CVs.")


@app.callback()
def main() -> None:
    """cv-builder command-line tool."""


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
