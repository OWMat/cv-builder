"""Better lines for a whole job, and the questions about it."""

from collections.abc import Callable

import pytest

from cvbuilder.assistant import JobRewrite, LineIdea, Question
from cvbuilder.lines import ChangedElsewhere, read
from cvbuilder.studio import Studio
from tests.conftest import BULLET, FakeClaude, line

Make = Callable[..., Studio]
PROJECT = "**Tide Tracker** | [github.com/example](https://github.com/example)"
QUESTION = "How many people use the forecasts?"
BETTER, NEW = "Forecasts tides at 12 stations", "Warns 3 harbours before high water"


def ideas(studio: Studio, *kinds: str) -> JobRewrite:
    """An answer of the AI about the project, whose only bullet has this number."""
    found = read(studio.cv_path.read_text(encoding="utf-8"))
    number = next(n for n, x in enumerate(found) if x.text == BULLET)
    texts = {"change": BETTER, "new": NEW, "drop": ""}
    about = {"line": number, "reason": "It is clearer", "guesses": [], "cards": []}
    asked = [Question(question=QUESTION, why="It shows the scale")]
    return JobRewrite(
        lines=[LineIdea(kind=kind, text=texts[kind], **about) for kind in kinds], questions=asked
    )


@pytest.fixture
def studio(make_studio: Make) -> Studio:
    return make_studio(FakeClaude())


def rewrite(studio: Studio, *kinds: str) -> None:
    studio.ai.answers = [ideas(studio, *kinds)]
    studio.jobs.rewrite(line(studio, PROJECT)["start"], PROJECT)


def job(studio: Studio) -> dict:
    return next(job for job in studio.state()["jobs"] if job["text"] == PROJECT)


def use_all(studio: Studio) -> None:
    studio.jobs.use(PROJECT, [proposal["id"] for proposal in job(studio)["proposals"]])


def test_a_rewrite_only_proposes(studio: Studio) -> None:
    before = studio.cv_path.read_text(encoding="utf-8")
    rewrite(studio, "change", "new")
    assert studio.cv_path.read_text(encoding="utf-8") == before
    assert [(p["kind"], p["line"], p["text"]) for p in job(studio)["proposals"]] == [
        ("change", BULLET, BETTER),
        ("new", BULLET, NEW),
    ]
    assert job(studio)["proposals"][1]["guesses"] == ["3"]  # a number that nobody told the AI
    assert "jamie@example.com" not in studio.ai.asked[0]


def test_all_proposals_are_one_undo(studio: Studio) -> None:
    before = studio.cv_path.read_text(encoding="utf-8")
    rewrite(studio, "change", "new")
    use_all(studio)
    texts = [found["text"] for found in studio.state()["lines"]]
    assert texts.index(NEW) == texts.index(BETTER) + 1
    assert line(studio, NEW)["unsure"] == ["3"]
    assert line(studio, NEW)["places"]  # the page was made again
    assert job(studio)["proposals"] == []
    studio.undo()
    assert studio.cv_path.read_text(encoding="utf-8") == before
    assert len(job(studio)["proposals"]) == 2


def test_a_line_can_be_dropped_and_an_idea_skipped(studio: Studio) -> None:
    rewrite(studio, "new", "drop")
    new, drop = job(studio)["proposals"]
    studio.jobs.use(PROJECT, [new["id"]])
    rejected = studio.jobs.skip(PROJECT, drop["id"])
    assert job(studio)["proposals"] == []
    assert line(studio, BULLET)
    rewrite(studio, "drop")
    assert job(studio)["proposals"] == []  # they said no to that
    studio.rejected.allow(studio.cv_path, rejected)
    rewrite(studio, "drop")
    use_all(studio)
    assert BULLET not in [found["text"] for found in studio.state()["lines"]]
    with pytest.raises(ValueError, match="not there any more"):
        studio.jobs.use(PROJECT, [drop["id"]])


def test_an_answer_is_used_next_time_and_becomes_a_note(studio: Studio) -> None:
    rewrite(studio, "change")
    studio.jobs.answer(PROJECT, QUESTION, "About 40, ask jamie@example.com")
    assert (job(studio)["questions"], job(studio)["fresh"]) == ([], True)
    [note] = studio.inbox.notes()
    assert QUESTION in note.text and "About 40" in note.text
    rewrite(studio, "change")
    assert "About 40, ask [email]" in studio.ai.asked[-1]
    assert (job(studio)["questions"], job(studio)["fresh"]) == ([], False)  # not asked again


def test_a_job_that_changed_is_refused(studio: Studio) -> None:
    with pytest.raises(ChangedElsewhere):
        studio.jobs.rewrite(0, PROJECT)
