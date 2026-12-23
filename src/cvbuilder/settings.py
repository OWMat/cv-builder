"""Settings and API keys, in a local `.env` file. That file never goes to GitHub."""

import os
import re
from pathlib import Path

ENV_FILE = Path(".env")


def load_env() -> None:
    """Read `NAME=value` lines. A variable that is already set in the terminal wins."""
    if not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        name, separator, value = line.partition("=")
        if separator and not name.lstrip().startswith("#"):
            os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


def setting(name: str, default: str = "") -> str:
    """A setting, where an empty value counts as not set."""
    return os.environ.get(name, "").strip() or default


def save_setting(name: str, value: str) -> None:
    """Change one setting, and leave the other lines in the file as they are."""
    if not value.isprintable():
        raise ValueError("a setting is one line of normal text")
    text = ENV_FILE.read_text(encoding="utf-8") if ENV_FILE.exists() else ""
    line = f"{name}={value}"
    text, found = re.subn(rf"(?m)^\s*{name}\s*=.*$", lambda _: line, text)
    if not found:
        text = f"{text.rstrip()}\n{line}\n".lstrip()
    ENV_FILE.write_text(text, encoding="utf-8", newline="\n")
    os.environ[name] = value
