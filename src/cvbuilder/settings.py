"""Settings from a local `.env` file, such as API keys. That file never goes to GitHub."""

import os
from pathlib import Path


def load_env(path: Path = Path(".env")) -> None:
    """Read `NAME=value` lines. A variable that is already set in the terminal wins."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        name, separator, value = line.partition("=")
        if separator and not name.lstrip().startswith("#"):
            os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


def setting(name: str, default: str = "") -> str:
    """A setting, where an empty value counts as not set."""
    return os.environ.get(name, "").strip() or default
