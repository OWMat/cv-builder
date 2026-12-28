import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from pydantic import BaseModel

from cvbuilder import settings
from cvbuilder.ai import AI, JOBS
from cvbuilder.assistant import Claims
from cvbuilder.costs import Costs
from cvbuilder.models import PROVIDERS, AIError, Usage
from cvbuilder.studio import Studio

DATA = Path(__file__).parent / "data"
BULLET = "Forecasts water levels at 12 stations, tested on 2,000 days"


class FakeClaude(AI):
    """Gives answers that were prepared in the test, and remembers what it was asked.

    The second check finds nothing, unless `claims` says something else.
    """

    def __init__(self, *answers: BaseModel | Exception) -> None:
        super().__init__(Costs(Path("set by make_studio")))
        self.answers = list(answers)
        self.asked: list[str] = []
        self.claims: Claims | Exception = Claims(claims=[])
        self.checked: list[str] = []  # what the second check was asked

    def is_available(self, provider: str) -> bool:
        return provider == "claude"

    def _send(self, model, key, background, task, answer, used):
        if answer is Claims:
            self.checked.append(f"{background}\n{task}")
            if isinstance(self.claims, Exception):
                raise self.claims
            return self.claims
        self.asked.append(f"{background}\n{task}")
        given = self.answers.pop(0)
        if isinstance(given, Exception):
            raise given
        assert isinstance(given, answer)
        used(Usage(out=1000))
        return given


@pytest.fixture(autouse=True)
def no_real_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never see or change the real keys, and never start the real Claude Code."""
    monkeypatch.setattr(settings, "ENV_FILE", tmp_path / ".env")
    monkeypatch.setattr("cvbuilder.claude_code.shutil.which", lambda name: None)
    names = [provider.key_name for provider in PROVIDERS.values() if provider.key_name]
    for name in [*names, "MONTHLY_LIMIT", *(job[0] for job in JOBS.values())]:
        monkeypatch.setenv(name, "")


@pytest.fixture
def make_studio(tmp_path: Path) -> Callable[..., Studio]:
    """A studio with the fictional CV and one card in the knowledge base."""

    def make(ai: AI | None = None) -> Studio:
        cv_path = Path(shutil.copy(DATA / "cv.md", tmp_path))
        if ai:
            ai.costs = Costs(tmp_path / "ai-costs.json")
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
