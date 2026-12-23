"""Command-line interface: `uv run cv --help`."""

import shutil
import threading
import urllib.request
from functools import partial
from pathlib import Path
from typing import Annotated

import typer
import uvicorn

from cvbuilder import desktop, privacy
from cvbuilder.build import build as build_cv
from cvbuilder.claude import AIError, Claude
from cvbuilder.claude_code import ClaudeCode
from cvbuilder.phone import create_phone_app, local_address, phone_key
from cvbuilder.settings import load_env, setting
from cvbuilder.studio import Studio
from cvbuilder.web import create_app

app = typer.Typer(help="An AI CV builder that knows your whole career.", no_args_is_help=True)
CvPath = Annotated[Path, typer.Argument(help="The CV, in Markdown.")]
PERSONAL = Path("personal")
DEFAULT_CV = PERSONAL / "cv.md"


def _fail(message: str) -> typer.Exit:
    typer.secho(message, fg="red", err=True)
    return typer.Exit(code=1)


@app.command()
def studio(
    cv_path: CvPath = DEFAULT_CV,
    port: int = 8377,
    phone: Annotated[
        bool, typer.Option("--phone", help="Also open a page for your phone, on your own Wi-Fi.")
    ] = False,
    claude_code: Annotated[
        bool,
        typer.Option("--claude-code", help="Use Claude Code, even with an API key."),
    ] = False,
    browser: bool = True,
) -> None:
    """Work on your CV and your knowledge base, in a window of its own."""
    url = f"http://127.0.0.1:{port}"
    if browser and _is_running(url):
        desktop.show_window(url)
        return
    if not cv_path.exists():
        raise _fail(f"{cv_path} does not exist yet. The README shows how to start one.")
    load_env()
    try:
        ai = _find_ai(claude_code)
    except AIError as error:
        raise _fail(str(error)) from error
    current = Studio(cv_path, PERSONAL, ai)
    source = {"key": "with your API key", "plan": "with your Claude Code login"}
    typer.echo(f"AI: {source[ai.payment] if ai else 'off, add an API key to .env'}")
    typer.echo("Close the window or press Ctrl+C to stop." if browser else f"Studio: {url}")
    if phone:
        _open_for_phone(current, port + 1)
    config = uvicorn.Config(
        create_app(current, port), host="127.0.0.1", port=port, log_level="warning"
    )
    server = uvicorn.Server(config)
    if browser:
        stop = partial(setattr, server, "should_exit", True)
        threading.Timer(1, desktop.show_window, [url, stop]).start()
    server.run()


def _find_ai(claude_code: bool) -> Claude | None:
    """Claude through the API key, or else through Claude Code when that is installed."""
    key = setting("ANTHROPIC_API_KEY")
    if claude_code or (not key and shutil.which("claude")):
        return ClaudeCode()
    return Claude(key) if key else None


def _is_running(url: str) -> bool:
    """Whether the studio is already open, for example in another window."""
    try:
        with urllib.request.urlopen(url, timeout=1) as page:
            return b"<title>CV Builder</title>" in page.read()
    except OSError:
        return False


@app.command()
def shortcut() -> None:
    """Put an icon on your Windows desktop that opens the studio."""
    try:
        path = desktop.make_shortcut(Path.cwd())
    except ValueError as error:
        raise _fail(str(error)) from error
    typer.echo(f"Made {path}")


def _open_for_phone(current: Studio, port: int) -> None:
    """Serve the phone page next to the studio."""
    key = phone_key(PERSONAL)
    try:
        current.phone_link = f"http://{local_address()}:{port}/?key={key}"
    except ValueError as error:
        raise _fail(str(error)) from error
    typer.echo(f"Phone: {current.phone_link} (on the same Wi-Fi)")
    config = uvicorn.Config(
        create_phone_app(current, key), host="0.0.0.0", port=port, log_level="warning"
    )
    threading.Thread(target=uvicorn.Server(config).run, daemon=True).start()


@app.command()
def build(cv_path: CvPath = DEFAULT_CV) -> None:
    """Turn a CV into a PDF, without opening the studio."""
    try:
        pdf_path, rendered = build_cv(cv_path)
    except (FileNotFoundError, ValueError) as error:
        raise _fail(f"{cv_path}: {error}") from error
    typer.echo(f"Built {pdf_path}")
    for warning in rendered.warnings:
        typer.secho(warning, fg="yellow")


@app.command("privacy-check")
def privacy_check(history: bool = False) -> None:
    """Find personal data in staged files, or in everything a push publishes (--history)."""
    terms = privacy.load_terms()
    if not terms:
        raise _fail("No search terms: list your name and employers in personal/privacy.txt.")
    found = privacy.check_history(terms) if history else privacy.check_staged(terms)
    if found:
        lines = [f"  {violation.path}: {violation.reason}" for violation in found]
        raise _fail("\n".join(["Blocked: possible personal data or API key found.", *lines]))
    typer.echo(f"privacy-check: clean ({len(terms)} terms).")
