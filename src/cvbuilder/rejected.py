"""Remembers which ideas the user turned down, so the AI does not come back with them.

An idea belongs to the CV it was made for, in `<cv>.rejected.json`. When it is not true, or not how
the user wants to say things, that goes for every CV, so then it moves to `personal/rejected.json`.
"""

import json
import secrets
from pathlib import Path

REASONS = {"untrue": "not true", "style": "not how they want to say it"}
MOST = 40  # ideas that the AI reads, the newest ones

INTRO = """They turned down these ideas before. Do not bring them back, also not in other words.
"Not true" means that the claim is wrong, whatever a card says: never make it again."""

Idea = dict[str, str]


class Rejected:
    """The ideas that the user does not want to see again."""

    def __init__(self, personal: Path) -> None:
        self.shared = personal / "rejected.json"

    def all(self, cv_path: Path) -> list[Idea]:
        """What was turned down for this CV, or for all of them."""
        return [*_read(self._own(cv_path)), *_read(self.shared)]

    def add(self, cv_path: Path, kind: str, line: str, text: str) -> str:
        """Remember an idea about a line. Gives the id to say more about it."""
        if known := self._find(cv_path, kind, line, text):
            return known["id"]
        idea = {"id": secrets.token_hex(4), "kind": kind, "line": line, "text": text, "why": ""}
        own = self._own(cv_path)
        _write(own, [*_read(own), idea])
        return idea["id"]

    def explain(self, cv_path: Path, idea_id: str, why: str) -> None:
        """Remember why. These reasons go for every CV."""
        if why not in REASONS:
            raise ValueError("this reason does not exist")
        idea = next((idea for idea in self.all(cv_path) if idea["id"] == idea_id), None)
        if idea is None:
            raise ValueError("this idea is not there any more")
        self.allow(cv_path, idea_id)
        _write(self.shared, [*_read(self.shared), idea | {"why": why}])

    def allow(self, cv_path: Path, idea_id: str) -> None:
        """Let the AI propose this again."""
        for path in (self.shared, self._own(cv_path)):
            ideas = _read(path)
            left = [idea for idea in ideas if idea["id"] != idea_id]
            if left != ideas:
                _write(path, left)

    def covers(self, cv_path: Path, kind: str, line: str, text: str) -> bool:
        """Whether the user already said no to exactly this."""
        return self._find(cv_path, kind, line, text) is not None

    def for_ai(self, cv_path: Path) -> str:
        """The ideas as a part of a question, or nothing when there are none."""
        rows = [_describe(idea) for idea in self.all(cv_path)[-MOST:]]
        return "\n".join([INTRO, *rows]) if rows else ""

    def _find(self, cv_path: Path, kind: str, line: str, text: str) -> Idea | None:
        for idea in self.all(cv_path):
            # A wording is the same idea wherever it would go. Without one, it is about the line.
            same_text = bool(text) and _plain(idea["text"]) == _plain(text)
            same_line = not text and (idea["kind"], idea["line"]) == (kind, line)
            if same_text or same_line:
                return idea
        return None

    @staticmethod
    def _own(cv_path: Path) -> Path:
        return cv_path.with_suffix(".rejected.json")


def _describe(idea: Idea) -> str:
    says = {"drop": "Leave out this line", "first": "Move this line to the top"}
    what = says.get(idea["kind"], "Write")
    why = f" ({REASONS[idea['why']]})" if idea["why"] else ""
    return f'- {what}: "{idea["text"] or idea["line"]}"{why}'


def _plain(text: str) -> str:
    return " ".join(text.replace("*", "").lower().split()).rstrip(".")


def _read(path: Path) -> list[Idea]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def _write(path: Path, ideas: list[Idea]) -> None:
    text = json.dumps(ideas, ensure_ascii=False, indent=2) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")
