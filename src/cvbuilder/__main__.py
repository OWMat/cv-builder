"""Start with `python -m cvbuilder`; the desktop shortcut does this, without a terminal."""

import sys
from pathlib import Path

from cvbuilder.cli import app

LOG = Path("personal") / "studio.log"

if __name__ == "__main__":
    if sys.stdout is None:  # there is no terminal, so messages go to a file
        sys.stdout = sys.stderr = LOG.open("w", encoding="utf-8", buffering=1)
    app(prog_name="cv")
