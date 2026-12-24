"""No real window or shortcut: the programs that make them are replaced."""

import subprocess
import sys
from pathlib import Path

import pytest

from cvbuilder import desktop, start, taskbar


@pytest.mark.parametrize(("seconds", "stopped"), [(60, True), (1, False)])
def test_closing_the_window_stops_the_studio(
    monkeypatch: pytest.MonkeyPatch, seconds: int, stopped: bool
) -> None:
    """A browser that stops at once gave the page to a window that is still open."""
    clock = iter([0, seconds])
    commands: list[list[str]] = []
    claims: list[tuple[Path, str]] = []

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
    monkeypatch.setattr(desktop.taskbar, "claim", lambda window, *claim: claims.append(claim))
    desktop.show_window("http://127.0.0.1:1", lambda: closed.append(True))
    assert "--app=http://127.0.0.1:1" in commands[0]
    [(icon, command)] = claims  # what the taskbar shows, and starts when the icon is pinned
    assert icon == desktop.ICON
    assert "chrome" not in command
    packages = Path(pytest.__file__).parents[1]  # also when another Python starts the app
    assert f'"{desktop.START}" "{packages}"' in command
    assert closed == ([True] if stopped else [])


def test_without_chrome_or_edge_the_normal_browser_opens(monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[str] = []
    monkeypatch.setattr(desktop, "find_browser", lambda: None)
    monkeypatch.setattr("webbrowser.open", opened.append)
    desktop.show_window("http://127.0.0.1:1")
    assert opened == ["http://127.0.0.1:1"]


def test_shortcuts_start_in_the_right_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    def run(command: list[str], env: dict[str, str], **options: bool) -> object:
        assert env["CV_FOLDER"] == str(Path("my cv"))
        assert "my cv" not in " ".join(command)
        assert str(desktop.START) in env["CV_ARGUMENTS"]
        return subprocess.CompletedProcess(command, 0, stdout="Desktop/CV.lnk\nStart/CV.lnk\n")

    monkeypatch.setattr("sys.platform", "win32")
    monkeypatch.setattr("subprocess.run", run)
    claimed: list[Path] = []
    monkeypatch.setattr(desktop.taskbar, "claim_shortcut", claimed.append)
    paths = [Path("Desktop/CV.lnk"), Path("Start/CV.lnk")]
    assert desktop.make_shortcuts(Path("my cv")) == paths == claimed


def test_the_icon_exists() -> None:
    assert desktop.ICON.read_bytes().startswith(b"\0\0\1\0")


def test_a_pinned_icon_finds_its_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Windows starts a pinned icon in a folder of its own choice."""
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "my cv"
    folder.mkdir()
    started: list[Path] = []
    monkeypatch.setattr("cvbuilder.cli.app", lambda *_, **__: started.append(Path.cwd()))
    packages = folder / ".venv" / "Lib" / "site-packages"
    packages.mkdir(parents=True)
    for arguments in ([str(packages)], [str(tmp_path), str(folder)]):
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr("sys.path", ["the folder of start.py", *sys.path])
        monkeypatch.setattr("sys.argv", ["start.py", *arguments])
        start.main()
    assert started == [folder, folder]


def test_only_the_new_window_is_claimed(monkeypatch: pytest.MonkeyPatch) -> None:
    """The studio can be open already, in a window that has its icon."""
    seen = iter([[1], [1], [1, 2]])
    claimed: list[int] = []
    monkeypatch.setattr(taskbar, "_windows", lambda process_id: next(seen))
    monkeypatch.setattr(taskbar, "_claim_window", lambda window, *_: claimed.append(window))
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    program = subprocess.CompletedProcess([], 0)
    program.pid = 7
    taskbar.claim(program, desktop.ICON, "start")
    assert claimed == [2]
