"""The path behind the main button: questions first, then one list of proposals, then a fresh look.

The steps use the same parts as the separate tools. The questions are kept with those of the jobs,
the proposals in the plan, and only the step itself is in `<cv>.improve.json`.
"""

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

from cvbuilder import assistant, lines
from cvbuilder.jobs import WHOLE
from cvbuilder.vacancies import vacancy_text

if TYPE_CHECKING:
    from cvbuilder.studio import Studio


class Improve:
    """How far the user is with improving the open CV."""

    def __init__(self, studio: "Studio") -> None:
        self.studio = studio

    def state(self) -> dict[str, Any]:
        """The step ("", "questions", "proposals" or "look"), and the questions that are open."""
        cv_path = self.studio.cv_path
        path = self._path(cv_path)
        step = json.loads(path.read_text(encoding="utf-8"))["step"] if path.exists() else ""
        return {"step": step, "questions": self.studio.jobs.questions(cv_path, WHOLE)}

    def ask(self) -> None:
        """Start with the questions whose answers would do most for this CV."""
        studio = self.studio
        model = studio.ai.ready("review")
        with studio.lock:
            cv_path = studio.cv_path  # the user may open another CV while the AI is reading
            found = lines.read(studio.load()[0])
            answers = studio.jobs.answers(cv_path)
        questions = assistant.first_questions(
            studio.ai, studio.knowledge, found, answers, vacancy_text(cv_path)
        )
        with studio.lock:
            studio.jobs.set_questions(cv_path, WHOLE, questions, model.label)
            self._write(cv_path, "questions")

    def propose(self) -> None:
        """Make one list of what to change in the whole CV."""
        self._write(self.studio.whole.rework("improve"), "proposals")

    def look(self) -> None:
        """Let someone read the result who has no cards. Proposals that are left can go."""
        cv_path = self.studio.whole.look()
        self.studio.whole.clear(cv_path)
        self._write(cv_path, "look")

    @staticmethod
    def _path(cv_path: Path) -> Path:
        return cv_path.with_suffix(".improve.json")

    def _write(self, cv_path: Path, step: str) -> None:
        text = json.dumps({"step": step}) + "\n"
        self._path(cv_path).write_text(text, encoding="utf-8", newline="\n")
