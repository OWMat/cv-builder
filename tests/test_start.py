"""Opening the app: always the newest version, and nothing keeps running after the last window."""

import socket
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cvbuilder import cli, desktop


class Running:
    """A made-up studio that is already running, with a version that can be older."""

    def __init__(self, build: str) -> None:
        self.build, self.on, self.asked = build, True, 0

    def stop(self, url: str) -> None:
        self.asked += 1
        self.on = False


@pytest.fixture
def opened(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """What was opened or started, in order."""
    found: list[str] = []
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "build_id", lambda: "new")

    def show_window(url: str, when_closed: Callable[[], None]) -> None:
        found.append("window")
        when_closed()

    monkeypatch.setattr(desktop, "show_window", show_window)
    monkeypatch.setattr(cli.uvicorn.Server, "run", lambda _: found.append("server"))
    monkeypatch.setattr(cli.threading.Timer, "start", lambda _: None)
    yield found


def start(running: Running, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "_is_running", lambda _: running.on)
    monkeypatch.setattr(cli, "_build_of", lambda _: running.build)
    monkeypatch.setattr(cli, "_stop", running.stop)
    result = CliRunner().invoke(cli.app, ["studio"])
    assert result.exit_code == 0, result.output


def test_an_older_version_is_replaced(opened: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    running = Running("old")
    start(running, monkeypatch)
    assert running.asked == 1
    assert opened == ["server"]


def test_the_same_version_is_reused_and_stops_with_its_window(
    opened: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    running = Running("new")
    start(running, monkeypatch)
    assert opened == ["window"]
    assert running.asked == 1  # because the window closed


def test_stopping_is_quiet_when_nothing_runs() -> None:
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{free.getsockname()[1]}"
    cli._stop(url)
    assert cli._build_of(url) == ""
