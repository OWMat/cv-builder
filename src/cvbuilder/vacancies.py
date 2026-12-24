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
        base = slug(title)
        name, number = base, 2
        while (self.folder / name).exists():
            name, number = f"{base}-{number}", number + 1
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

    def remove(self, name: str) -> None:
        """Move a vacancy to the folder `deleted`, so a mistake can be put right."""
        folder = self.cv_path(name).parent
        deleted = self.folder / "deleted"
        deleted.mkdir(exist_ok=True)
        target, number = deleted / name, 2
        while target.exists():
            target, number = deleted / f"{name}-{number}", number + 1
        folder.replace(target)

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
        }

    @staticmethod
    def _save_info(folder: Path, info: dict[str, Any]) -> None:
        _write(folder / INFO, json.dumps(info, ensure_ascii=False, indent=2) + "\n")


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
