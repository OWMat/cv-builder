"""Vacancies: per job a folder with the text of the vacancy, and a CV that is made for it."""

from pathlib import Path

from cvbuilder.knowledge import CARD_ID, slug

FILE = "vacancy.md"


def vacancy_text(cv_path: Path) -> str:
    """The vacancy that a CV is made for; empty for the general CV."""
    path = cv_path.with_name(FILE)
    return path.read_text(encoding="utf-8").strip() if path.exists() else ""


class Vacancies:
    """The folder with all vacancies."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def titles(self) -> dict[str, str]:
        """The id and title of every vacancy."""
        found = {}
        for path in sorted(self.folder.glob(f"*/{FILE}")):
            first = path.read_text(encoding="utf-8").partition("\n")[0]
            found[path.parent.name] = first.lstrip("# ").strip() or path.parent.name
        return found

    def add(self, title: str, text: str, cv: str) -> str:
        """Save a vacancy, with a copy of the general CV to start from."""
        title = " ".join(title.split())
        if not title or not text.strip():
            raise ValueError("a vacancy needs a title and its text")
        base = slug(title)
        name, number = base, 2
        while (self.folder / name).exists():
            name, number = f"{base}-{number}", number + 1
        folder = self.folder / name
        folder.mkdir(parents=True)
        content = f"# {title}\n\n{text.strip()}\n"
        (folder / FILE).write_text(content, encoding="utf-8", newline="\n")
        (folder / "cv.md").write_text(cv, encoding="utf-8", newline="\n")
        return name

    def cv_path(self, name: str) -> Path:
        """The CV for a vacancy."""
        path = self.folder / name / "cv.md"
        if not CARD_ID.fullmatch(name) or not path.exists():
            raise ValueError("this vacancy does not exist")
        return path
