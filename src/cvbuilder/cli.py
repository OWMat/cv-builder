"""Command-line interface: `uv run cv --help`."""

import random
from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError

from cvbuilder import approvals, compare, grounding, privacy, render, store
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


def _load(spec_path: Path) -> tuple[CvSpec, FactBase, Path]:
    """Load a spec with its fact base and data folder."""
    try:
        folder = store.data_dir_of(spec_path)
        spec, facts = store.load_spec(spec_path), store.load_facts(folder / "facts.yaml")
    except (ValidationError, FileNotFoundError) as error:
        typer.secho(f"{spec_path}: {error}", fg="red", err=True)
        raise typer.Exit(code=1) from error
    return spec, facts, folder


def _load_checked(spec_path: Path) -> tuple[CvSpec, FactBase, Path]:
    """Load a spec; stop when a claim has no fact behind it or an approved line changed."""
    spec, facts, folder = _load(spec_path)
    problems = grounding.check(spec, facts) + approvals.check(spec, approvals.load(spec_path))
    if problems:
        typer.secho(f"{spec_path}: {len(problems)} problem(s)", fg="red", err=True)
        for problem in problems:
            typer.echo(f"  {problem}", err=True)
        raise typer.Exit(code=1)
    return spec, facts, folder


@app.command()
def check(spec_path: Path) -> None:
    """Check that claims are backed by the fact base and approved lines are unchanged."""
    _load_checked(spec_path)
    typer.echo(f"{spec_path}: sources, numbers, tools and skills all match the fact base.")
    typer.echo("Approved lines are unchanged.")


@app.command()
def build(spec_path: Path, png: bool = False) -> None:
    """Check a CV spec and build its one-page PDF (--png adds an image)."""
    spec, facts, folder = _load_checked(spec_path)
    try:
        pdf = render.render_pdf(spec, facts)
    except (render.PageCountError, render.UnreadableTextError) as error:
        typer.secho(f"{spec_path}: {error}", fg="red", err=True)
        raise typer.Exit(code=1) from error
    target = store.output_path(spec_path, folder)
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(pdf)
    if png:
        target.with_suffix(".png").write_bytes(render.render_png(spec, facts))
    typer.echo(f"Built {target} (1 page).")


@app.command()
def lines(spec_path: Path) -> None:
    """List the written lines of a CV with their address; approved lines get a mark."""
    spec, _, _ = _load(spec_path)
    approved = approvals.load(spec_path)
    for line in spec.lines():
        mark = "[approved]" if approvals.is_approved(line, approved) else "[open]"
        typer.echo(f"{mark} {line.address}\n    {line.text}")


@app.command()
def approve(
    spec_path: Path,
    addresses: Annotated[list[str] | None, typer.Argument()] = None,
    all_lines: bool = False,
) -> None:
    """Approve lines (e.g. `profile some-project:2`, or --all-lines), so they can't change."""
    spec, _, _ = _load(spec_path)
    chosen = [line.address for line in spec.lines()] if all_lines else addresses or []
    if not chosen:
        raise typer.BadParameter("name at least one line, or use --all-lines")
    try:
        result = approvals.approve(spec, approvals.load(spec_path), chosen)
    except ValueError as error:
        raise typer.BadParameter(str(error)) from error
    approvals.save(spec_path, result)
    typer.echo(f"Approved: {', '.join(chosen)}")


@app.command()
def release(spec_path: Path, fragment: str) -> None:
    """Withdraw the approval of the one line that contains FRAGMENT, so it may change again."""
    try:
        remaining, released = approvals.release(approvals.load(spec_path), fragment)
    except ValueError as error:
        raise typer.BadParameter(str(error)) from error
    approvals.save(spec_path, remaining)
    typer.echo(f"Released: {released}")


@app.command("compare")
def compare_versions(old_path: Path, new_path: Path, blind: bool = False) -> None:
    """Show what changed between two CVs, or save both as unnamed images (--blind)."""
    if blind:
        (old, old_facts, folder), (new, new_facts, _) = _load(old_path), _load(new_path)
        target = folder / "output" / "blind"
        images = render.render_png(old, old_facts), render.render_png(new, new_facts)
        compare.write_blind(*images, target, random.Random())
        typer.echo(f"Compare A.png and B.png in {target}, choose, then open key.txt.")
        return
    found = compare.changes(_load(old_path)[0], _load(new_path)[0])
    for change in found:
        typer.echo(f"{change.where}\n  old: {change.old or '-'}\n  new: {change.new or '-'}\n")
    typer.echo(f"{len(found)} line(s) differ.")


@app.command("privacy-check")
def privacy_check(history: bool = False) -> None:
    """Find personal data in staged files (pre-commit hook), or in all commits (--history)."""
    terms = privacy.load_terms()
    if not terms:
        typer.echo("privacy-check: no personal data found, only structural checks run.")
    violations = privacy.check_history(terms) if history else privacy.check_staged(terms)
    if violations:
        typer.secho("Blocked: possible personal data found.", fg="red", err=True)
        for violation in violations:
            typer.echo(f"  {violation.path}: {violation.reason}", err=True)
        raise typer.Exit(code=1)
    typer.echo("privacy-check: clean.")
