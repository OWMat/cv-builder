import io
import zipfile
from pathlib import Path

import pytest

from cvbuilder import backup
from cvbuilder.studio import Studio
from tests.conftest import BULLET, line


def packed(**files: str) -> bytes:
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as archive:
        for name, text in files.items():
            archive.writestr(name, text)
    return content.getvalue()


def test_a_backup_brings_everything_back(studio: Studio, tmp_path: Path) -> None:
    studio.add_vacancy("AI Engineer", "Python")
    studio.open("")
    content = studio.back_up()
    assert studio.state()["lastBackup"]
    studio.change(line(studio, BULLET)["start"], BULLET, "Something worse")
    studio.knowledge.save("New card", "work", "Text")
    (tmp_path / "knowledge" / "tide-tracker.md").unlink()
    studio.restore(content)
    assert line(studio, BULLET)
    # What was added later stays, and what was there before is kept in a backup of its own.
    assert {card.title for card in studio.knowledge.cards()} == {"New card", "Tide Tracker"}
    [kept] = (tmp_path / "backups").iterdir()
    with zipfile.ZipFile(kept) as archive:
        assert "Something worse" in archive.read("cv.md").decode()


def test_keys_and_old_backups_are_left_out(studio: Studio, tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("x")
    studio.restore(studio.back_up())
    with zipfile.ZipFile(io.BytesIO(studio.back_up())) as archive:
        names = archive.namelist()
    assert "cv.md" in names
    assert not [name for name in names if name.startswith((".git", "backups"))]


@pytest.mark.parametrize(
    "content",
    [
        b"not a zip",
        packed(**{"other.md": "x"}),
        packed(**{"cv.md": "x", "../outside.md": "x"}),
        packed(**{"cv.md": "x", "/outside.md": "x"}),
        packed(**{"cv.md": "x", "C:/outside.md": "x"}),
        packed(**{"cv.md": "x", ".git/hooks/pre-commit": "x"}),
    ],
)
def test_another_file_changes_nothing(content: bytes, studio: Studio, tmp_path: Path) -> None:
    before = sorted(tmp_path.rglob("*"))
    with pytest.raises(ValueError, match="backup"):
        backup.restore(tmp_path, content)
    assert sorted(tmp_path.rglob("*")) == before
    assert not (tmp_path.parent / "outside.md").exists()
