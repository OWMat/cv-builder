"""Everything the app knows about you in one file, and back again.

API keys are not in it: those are in `.env`, outside the folder `personal/`.
"""

import io
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath

FOLDER = "backups"  # copies that are made before a backup is put back
LAST = "last-backup.txt"
LEFT_OUT = {".git", FOLDER, LAST, "studio.log"}
CV = "cv.md"
MAX_SIZE = 500_000_000  # bytes, unpacked


def make(personal: Path) -> bytes:
    """A zip file with the whole folder."""
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(personal.rglob("*")):
            name = path.relative_to(personal)
            if path.is_file() and name.parts[0] not in LEFT_OUT:
                archive.write(path, name.as_posix())
    return packed.getvalue()


def file_name() -> str:
    """The name of a backup that is made now."""
    return f"cv-builder-backup-{datetime.now():%Y-%m-%d}.zip"


def remember(personal: Path) -> None:
    """Write down that a backup was made today."""
    (personal / LAST).write_text(f"{datetime.now():%Y-%m-%d}", encoding="utf-8")


def last(personal: Path) -> str:
    """The day of the last backup; empty when there is none."""
    path = personal / LAST
    return path.read_text(encoding="utf-8").strip() if path.exists() else ""


def restore(personal: Path, content: bytes) -> Path:
    """Put the files of a backup back. What is there now is first kept in `backups/`.

    Files that are not in the backup stay, so this never throws anything away.
    """
    files = _read(content)
    kept = personal / FOLDER / f"before-restore-{datetime.now():%Y-%m-%d-%H%M%S}.zip"
    kept.parent.mkdir(exist_ok=True)
    kept.write_bytes(make(personal))
    for name, data in files.items():
        path = personal / name
        if path.exists() and path.read_bytes() == data:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            path.write_bytes(data)
        except PermissionError as error:
            raise ValueError(f"close “{path.name}” in the other program, then try again") from error
    return kept


def _read(content: bytes) -> dict[str, bytes]:
    """The files in a backup, after checking that it is one of ours."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            infos = [info for info in archive.infolist() if not info.is_dir()]
            if sum(info.file_size for info in infos) > MAX_SIZE:
                raise ValueError("this backup is too large")
            if CV not in {info.filename for info in infos}:
                raise ValueError("this is not a backup of CV Builder")
            if not all(_is_inside(info.filename) for info in infos):
                raise ValueError("this backup has files that belong somewhere else")
            return {info.filename: archive.read(info) for info in infos}
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as error:
        raise ValueError("this is not a backup of CV Builder") from error


def _is_inside(name: str) -> bool:
    """Whether a file stays in the folder. A backup never has a reason to leave it."""
    path = PurePosixPath(name)
    unsafe = path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name
    return not unsafe and path.parts[0] not in LEFT_OUT
