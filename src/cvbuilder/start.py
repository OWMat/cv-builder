"""What the desktop icon runs, with the folder of the installed packages as its argument.

The `pythonw.exe` that uv puts in `.venv` still opens a terminal window. The original one does not,
but it has to be told where the packages are.
"""

import site
import sys
from pathlib import Path

LOG = Path("personal") / "studio.log"


def main() -> None:
    """Open the studio, with messages in a file because there is no terminal."""
    sys.path.pop(0)  # this folder, whose files are not meant to be imported by themselves
    site.addsitedir(sys.argv.pop())
    if sys.stdout is None:
        sys.stdout = sys.stderr = LOG.open("w", encoding="utf-8", buffering=1)

    from cvbuilder.cli import app

    app(["studio"], prog_name="cv")


if __name__ == "__main__":
    main()
