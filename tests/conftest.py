import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from pydantic import BaseModel

from cvbuilder.claude import AIError, Claude
from cvbuilder.studio import Studio

DATA = Path(__file__).parent / "data"
BULLET = "Forecasts water levels at 12 stations, tested on 2,000 days"


class FakeClaude(Claude):
    """Gives answers that were prepared in the test, and remembers what it was asked."""

    def __init__(self, *answers: BaseModel | Exception) -> None:
        super().__init__("no key")
        self.answers = list(answers)
        self.asked: list[str] = []

    def ask(self, background, task, answer, writing):
        self.asked.append(f"{background}\n{task}")
        given = self.answers.pop(0)
        if isinstance(given, Exception):
            raise given
        assert isinstance(given, answer)
        self.on_cost(0.001)
        return given


@pytest.fixture
def make_studio(tmp_path: Path) -> Callable[..., Studio]:
    """A studio with the fictional CV and one card in the knowledge base."""

    def make(ai: Claude | None = None) -> Studio:
        cv_path = Path(shutil.copy(DATA / "cv.md", tmp_path))
        studio = Studio(cv_path, tmp_path, ai)
        studio.knowledge.save("Tide Tracker", "project", "Forecasts for 12 stations.")
        return studio

    return make


@pytest.fixture
def studio(make_studio: Callable[..., Studio]) -> Studio:
    return make_studio()


def line(studio: Studio, text: str) -> dict:
    return next(line for line in studio.state()["lines"] if line["text"] == text)


def no_answer() -> AIError:
    return AIError("no credit")
