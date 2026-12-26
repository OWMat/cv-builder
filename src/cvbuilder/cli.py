"""Command-line interface: `uv run cv --help`."""

import json
import shutil
import threading
import time
import urllib.request
from functools import partial
from pathlib import Path
from typing import Annotated

import typer
import uvicorn

from cvbuilder import desktop, privacy
from cvbuilder.ai import JOBS
from cvbuilder.build import build as build_cv
from cvbuilder.phone import PhonePage
from cvbuilder.serving import build_id
from cvbuilder.settings import load_env
from cvbuilder.studio import EXAMPLE, Studio
from cvbuilder.web import create_app

app = typer.Typer(
    help="This app helps you keep track of your work and write your CV.", no_args_is_help=True
)
CvPath = Annotated[Path, typer.Argument(help="The CV, in Markdown.")]
PERSONAL = Path("personal")
DEFAULT_CV = PERSONAL / "cv.md"
STOP_TIME = 10  # seconds that an older version gets to stop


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
    browser: bool = True,
) -> None:
    """Work on your CV and your knowledge base, in a window of its own."""
    url = f"http://127.0.0.1:{port}"
    # The last window that closes stops the program, also when another program opened that window.
    stop = partial(_stop, url)
    if browser and _is_running(url):
        if _build_of(url) != build_id():
            stop()
        if _is_running(url):
            desktop.show_window(url, stop)
            return
    if not cv_path.exists():
        if cv_path != DEFAULT_CV:
            raise _fail(f"{cv_path} does not exist")
        cv_path.parent.mkdir(exist_ok=True)
        shutil.copy(EXAMPLE, cv_path)
    load_env()
    current = Studio(cv_path, PERSONAL)
    models = {model.label for job in JOBS if (model := current.ai.model(job))}
    typer.echo(f"AI: {', '.join(sorted(models)) or 'off, add an API key in Settings'}")
    typer.echo("Close the window or press Ctrl+C to stop." if browser else f"Studio: {url}")
    page = create_app(current, port)
    if phone:
        _open_for_phone(page.state.phone)
    config = uvicorn.Config(page, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    page.state.stop = partial(setattr, server, "should_exit", True)
    if browser:
        threading.Timer(1, desktop.show_window, [url, stop]).start()
    server.run()


def _is_running(url: str) -> bool:
    """Whether the studio is already open, for example in another window."""
    try:
        with urllib.request.urlopen(url, timeout=1) as page:
            return b"<title>CV Builder</title>" in page.read()
    except OSError:
        return False


def _build_of(url: str) -> str:
    """Which version of the code is running there."""
    try:
        with urllib.request.urlopen(f"{url}/api/build", timeout=2) as answer:
            return json.load(answer)["build"]
    except OSError:
        return ""


def _stop(url: str) -> None:
    """Ask the studio that is running there to stop, and wait until it did."""
    request = urllib.request.Request(f"{url}/api/stop", method="POST", headers={"X-CV-Studio": "1"})
    try:
        urllib.request.urlopen(request, timeout=5).close()
    except OSError:
        return  # it is gone already, or it is too old to know this question
    until = time.monotonic() + STOP_TIME
    while _is_running(url) and time.monotonic() < until:
        time.sleep(0.2)


@app.command()
def shortcut() -> None:
    """Put CV Builder on your Windows desktop and in the Start menu."""
    try:
        paths = desktop.make_shortcuts(Path.cwd())
    except ValueError as error:
        raise _fail(str(error)) from error
    typer.echo("\n".join(f"Made {path}" for path in paths))


def _open_for_phone(page: PhonePage) -> None:
    """Turn on the page for the phone, next to the studio."""
    try:
        page.start()
    except ValueError as error:
        raise _fail(str(error)) from error
    typer.echo(f"Phone: {page.studio.phone_link} (on the same Wi-Fi)")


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
