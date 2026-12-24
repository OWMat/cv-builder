"""What the desktop icon and a pinned icon run.

The arguments are the folder of the installed packages, and the folder that has `personal/` in it.
The second one can be left out when that is the folder of the project.

The `pythonw.exe` that uv puts in `.venv` still opens a terminal window. The original one does not,
but it has to be told where the packages are.
"""

import os
import site
import sys
from pathlib import Path

LOG = Path("personal") / "studio.log"


def project_of(packages: Path) -> Path:
    """The folder of the project, from the packages in `.venv/Lib/site-packages`."""
    return packages.parents[2]


def main() -> None:
    """Open the studio, with messages in a file because there is no terminal."""
    sys.path.pop(0)  # this folder, whose files are not meant to be imported by themselves
    packages, *folder = sys.argv[1:]
    site.addsitedir(packages)
    # A shortcut starts in the right folder by itself, but a pinned icon does not.
    os.chdir(folder[0] if folder else project_of(Path(packages)))
    if sys.stdout is None:
        sys.stdout = sys.stderr = LOG.open("w", encoding="utf-8", buffering=1)

    from cvbuilder.cli import app

    app(["studio"], prog_name="cv")


if __name__ == "__main__":
    main()
