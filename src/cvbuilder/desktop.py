"""Makes the studio feel like a normal app: its own window, and an icon on the desktop."""

import os
import shutil
import subprocess
import sys
import time
import webbrowser
from collections.abc import Callable
from importlib.metadata import distribution
from pathlib import Path

from cvbuilder import taskbar
from cvbuilder.start import project_of

ICON = Path(__file__).parent / "assets" / "icon.ico"
START = Path(__file__).with_name("start.py")
HANDED_OVER = 5  # seconds; a browser that stops sooner gave the page to another window

# The paths go through the environment, so no character in them can be read as code.
SHORTCUT_SCRIPT = """
$shell = New-Object -ComObject WScript.Shell
foreach ($place in 'Desktop', 'Programs') {
  $path = Join-Path $shell.SpecialFolders.Item($place) 'CV Builder.lnk'
  $link = $shell.CreateShortcut($path)
  $link.TargetPath = $env:CV_PROGRAM
  $link.Arguments = $env:CV_ARGUMENTS
  $link.WorkingDirectory = $env:CV_FOLDER
  $link.IconLocation = $env:CV_ICON
  $link.Save()
  $path
}
"""


def find_browser() -> str | None:
    """Chrome or Edge: these can show a page in a window of its own."""
    folders = [os.environ.get(name) for name in ("ProgramFiles", "ProgramFiles(x86)")]
    folders.append(os.environ.get("LOCALAPPDATA"))
    programs = ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe")
    paths = [Path(folder) / program for program in programs for folder in folders if folder]
    paths.append(Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"))
    found = next((str(path) for path in paths if path.exists()), None)
    return found or shutil.which("google-chrome") or shutil.which("chromium")


def _start_command(folder: Path) -> tuple[str, str]:
    """The program and its arguments that open the studio in a folder, without a terminal."""
    program = Path(sys.base_prefix) / "pythonw.exe"
    # Not from `sysconfig`: the desktop icon runs another Python than the one in `.venv`.
    packages = Path(distribution("cvbuilder").locate_file("")).resolve()
    arguments = f'"{START}" "{packages}"'
    if folder != project_of(packages):  # Windows does not accept a long command for a window
        arguments += f' "{folder}"'
    return str(program), arguments


def show_window(url: str, when_closed: Callable[[], None] = lambda: None) -> None:
    """Show the studio in its own window, and wait until that is closed."""
    browser = find_browser()
    if browser is None:
        webbrowser.open(url)
        return
    # With its own profile the window is a separate program, so we can see when it is closed.
    profile = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache") / "cv-builder"
    options = [f"--app={url}", f"--user-data-dir={profile}", "--window-size=1440,960"]
    started = time.monotonic()
    window = subprocess.Popen([browser, *options, "--no-first-run", "--no-default-browser-check"])
    if sys.platform == "win32":
        program, arguments = _start_command(Path.cwd())
        taskbar.claim(window, ICON, f'"{program}" {arguments}')
    window.wait()
    if time.monotonic() - started > HANDED_OVER:
        when_closed()


def make_shortcuts(folder: Path) -> list[Path]:
    """Put the studio on the Windows desktop and in the Start menu, for this folder."""
    if sys.platform != "win32":
        raise ValueError("this only works on Windows")
    program, arguments = _start_command(folder)
    done = subprocess.run(
        ["powershell", "-NoProfile", "-Command", SHORTCUT_SCRIPT],
        env=os.environ
        | {
            "CV_PROGRAM": program,
            "CV_ARGUMENTS": arguments,
            "CV_FOLDER": str(folder),
            "CV_ICON": str(ICON),
        },
        capture_output=True,
        text=True,
    )
    paths = [Path(line.strip()) for line in done.stdout.splitlines() if line.strip()]
    if done.returncode or not paths:
        raise ValueError(f"the shortcuts could not be made: {done.stderr.strip()}")
    for path in paths:
        taskbar.claim_shortcut(path)
    return paths
