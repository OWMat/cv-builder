"""Vacancies: per job a folder with the text of the vacancy, and a CV and letter made for it."""

import json
from datetime import date
from pathlib import Path
from typing import Any

from cvbuilder.design import design_path
from cvbuilder.knowledge import CARD_ID, slug
from cvbuilder.lines import read

FILE = "vacancy.md"
INFO = "info.json"
STATUSES = {
    "writing": "Writing",
    "sent": "Sent",
    "interview": "Interview",
    "offer": "Offer",
    "closed": "Closed",
}


def vacancy_text(cv_path: Path) -> str:
    """The vacancy that a CV is made for; empty for the general CV."""
    path = cv_path.with_name(FILE)
    return path.read_text(encoding="utf-8").strip() if path.exists() else ""


class Vacancies:
    """The folder with all vacancies."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def all(self) -> list[dict[str, Any]]:
        """Every vacancy, the newest first, with how far you are and how well you match."""
        found = [self._describe(path.parent) for path in self.folder.glob(f"*/{FILE}")]
        found.sort(key=lambda vacancy: vacancy["title"].lower())
        return sorted(found, key=lambda vacancy: vacancy["added"], reverse=True)

    def add(self, title: str, text: str, source: Path, came_from: str = "") -> str:
        """Save a vacancy, with a copy of a CV and its design to start from.

        The text it starts with is remembered, so lines that are new in the source can be offered.
        """
        title = " ".join(title.split())
        if not title or not text.strip():
            raise ValueError("a vacancy needs a title and its text")
        name = _free_name(self.folder, slug(title))
        folder = self.folder / name
        folder.mkdir(parents=True)
        _write(folder / FILE, f"# {title}\n\n{text.strip()}\n")
        markdown = source.read_text(encoding="utf-8")
        _write(folder / "cv.md", markdown)
        design = design_path(source)
        if design.exists():
            _write(design_path(folder / "cv.md"), design.read_text(encoding="utf-8"))
        start = [line.text for line in read(markdown)]
        info = {"status": "writing", "added": date.today().isoformat(), "from": came_from}
        self._save_info(folder, info | {"start": start})
        return name

    def info(self, name: str) -> dict[str, Any]:
        """What is known about a vacancy: its status, and the CV that it started from."""
        return _read_json(self.cv_path(name).parent / INFO)

    def set_status(self, name: str, status: str) -> None:
        """Remember how far an application is."""
        if status not in STATUSES:
            raise ValueError("this status does not exist")
        folder = self.cv_path(name).parent
        self._save_info(folder, _read_json(folder / INFO) | {"status": status})

    def set_next(self, name: str, text: str, day: str) -> None:
        """Remember what to do next for an application, and when. Without a text, nothing."""
        if day:
            date.fromisoformat(day)
        folder, text = self.cv_path(name).parent, " ".join(text.split())
        step = {"text": text, "date": day} if text else None
        self._save_info(folder, _read_json(folder / INFO) | {"next": step})

    @staticmethod
    def sent_path(cv_path: Path, kind: str) -> Path:
        """The copy of the "cv" or "letter" that went to the employer."""
        if kind not in ("cv", "letter"):
            raise ValueError("this file does not exist")
        return cv_path.with_name("sent") / f"{kind}.pdf"

    def remember_sent(self, name: str) -> None:
        """Write down that the CV was sent today."""
        folder = self.cv_path(name).parent
        today = date.today().isoformat()
        self._save_info(folder, _read_json(folder / INFO) | {"sent": today})

    def is_sent(self, name: str) -> bool:
        """Whether the employer has this CV, so it should stay as it is."""
        return self.info(name).get("status", "writing") != "writing"

    def remove(self, name: str) -> str:
        """Move a vacancy to the folder `deleted`, and give the name it has there."""
        folder = self.cv_path(name).parent
        deleted = self.folder / "deleted"
        deleted.mkdir(exist_ok=True)
        new_name = _free_name(deleted, name)
        folder.replace(deleted / new_name)
        return new_name

    def restore(self, deleted: str, name: str) -> None:
        """Put a removed vacancy back, under its old name unless another one has that now."""
        if not CARD_ID.fullmatch(name):
            raise ValueError("this vacancy does not exist")
        folder = Vacancies(self.folder / "deleted").cv_path(deleted).parent
        folder.replace(self.folder / _free_name(self.folder, name))

    def cv_path(self, name: str) -> Path:
        """The CV for a vacancy."""
        path = self.folder / name / "cv.md"
        if not CARD_ID.fullmatch(name) or not path.exists():
            raise ValueError("this vacancy does not exist")
        return path

    @staticmethod
    def _describe(folder: Path) -> dict[str, Any]:
        first = (folder / FILE).read_text(encoding="utf-8").partition("\n")[0]
        info = _read_json(folder / INFO)
        matches = [
            r["match"] for r in _read_json(folder / "cv.review.json").get("requirements", [])
        ]
        return {
            "id": folder.name,
            "title": first.lstrip("# ").strip() or folder.name,
            "status": info.get("status", "writing"),
            "added": info.get("added", ""),
            "matches": {match: matches.count(match) for match in ("strong", "partly", "missing")},
            "letter": (folder / "letter.md").exists(),
            "next": info.get("next"),
            "sent": info.get("sent", ""),
            "sentLetter": (folder / "sent" / "letter.pdf").exists(),
        }

    @staticmethod
    def _save_info(folder: Path, info: dict[str, Any]) -> None:
        _write(folder / INFO, json.dumps(info, ensure_ascii=False, indent=2) + "\n")


def _free_name(folder: Path, base: str) -> str:
    """A name that nothing in the folder has yet."""
    name, number = base, 2
    while (folder / name).exists():
        name, number = f"{base}-{number}", number + 1
    return name


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
