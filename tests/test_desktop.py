"""No real window or shortcut: the programs that make them are replaced."""

import subprocess
from pathlib import Path

import pytest

from cvbuilder import desktop


@pytest.mark.parametrize(("seconds", "stopped"), [(60, True), (1, False)])
def test_closing_the_window_stops_the_studio(
    monkeypatch: pytest.MonkeyPatch, seconds: int, stopped: bool
) -> None:
    """A browser that stops at once gave the page to a window that is still open."""
    clock = iter([0, seconds])
    commands: list[list[str]] = []
    icons: list[Path] = []

    class Browser:
        def __init__(self, command: list[str]) -> None:
            commands.append(command)

        def wait(self) -> None:
            pass

    closed: list[bool] = []
    monkeypatch.setattr(desktop, "find_browser", lambda: "chrome")
    monkeypatch.setattr("time.monotonic", lambda: next(clock))
    monkeypatch.setattr("subprocess.Popen", Browser)
    monkeypatch.setattr("sys.platform", "win32")
    monkeypatch.setattr(desktop.taskbar, "use_icon", lambda window, icon: icons.append(icon))
    desktop.show_window("http://127.0.0.1:1", lambda: closed.append(True))
    assert "--app=http://127.0.0.1:1" in commands[0]
    assert icons == [desktop.ICON]
    assert closed == ([True] if stopped else [])


def test_without_chrome_or_edge_the_normal_browser_opens(monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[str] = []
    monkeypatch.setattr(desktop, "find_browser", lambda: None)
    monkeypatch.setattr("webbrowser.open", opened.append)
    desktop.show_window("http://127.0.0.1:1")
    assert opened == ["http://127.0.0.1:1"]


def test_a_shortcut_starts_in_the_right_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    def run(command: list[str], env: dict[str, str], **options: bool) -> object:
        assert env["CV_FOLDER"] == str(Path("my cv"))
        assert "my cv" not in " ".join(command)
        assert str(desktop.START) in env["CV_ARGUMENTS"]
        return subprocess.CompletedProcess(command, 0, stdout="Desktop/CV Builder.lnk\n")

    monkeypatch.setattr("sys.platform", "win32")
    monkeypatch.setattr("subprocess.run", run)
    assert desktop.make_shortcut(Path("my cv")) == Path("Desktop/CV Builder.lnk")


def test_the_icon_exists() -> None:
    assert desktop.ICON.read_bytes().startswith(b"\0\0\1\0")
