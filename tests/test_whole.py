"""The CV as a whole: a stranger, a vacancy, one page, and the practice for an interview."""

from collections.abc import Callable

import pytest

from cvbuilder.assistant import (
    Doubt,
    Feedback,
    FirstLook,
    LikelyQuestion,
    Preparation,
    Rework,
    ReworkIdea,
)
from cvbuilder.checks import missing_words
from cvbuilder.lines import read
from cvbuilder.studio import Studio
from tests.conftest import BULLET, FakeClaude, line

Make = Callable[..., Studio]
VACANCY = "We work with Airflow and Power BI.\n- Python\n- ISO 27001"


@pytest.fixture
def studio(make_studio: Make) -> Studio:
    return make_studio(FakeClaude())


def number_of(studio: Studio, text: str) -> int:
    found = read(studio.cv_path.read_text(encoding="utf-8"))
    return next(n for n, x in enumerate(found) if x.text == text)


def idea(studio: Studio, kind: str, about: str, text: str = "") -> ReworkIdea:
    place = number_of(studio, about)
    about = {"reason": "Clearer", "guesses": [], "cards": []}
    return ReworkIdea(kind=kind, line=place, text=text, **about)


def plan(studio: Studio) -> list[dict]:
    return studio.state()["whole"]["plan"]["proposals"]


def use_all(studio: Studio) -> None:
    studio.whole.use([proposal["id"] for proposal in plan(studio)])


def test_a_stranger_gets_the_cv_and_no_cards(studio: Studio) -> None:
    studio.knowledge.save("Secret plan", "work", "Only on a card.")
    doubts = [
        Doubt(line=number_of(studio, BULLET), doubt="How did you test it?"),
        Doubt(line=0, doubt="About the name"),
    ]
    studio.ai.answers = [FirstLook(who="An analyst", sticks=["12 stations"], doubts=doubts)]
    studio.whole.look()
    assert "Only on a card" not in studio.ai.asked[0]
    assert "jamie@example.com" not in studio.ai.asked[0]
    seen = studio.state()["whole"]["stranger"]
    assert [doubt["line"] for doubt in seen["doubts"]] == [BULLET]
    studio.change(line(studio, BULLET)["start"], BULLET, "Something else")
    assert studio.state()["whole"]["stranger"]["doubts"] == []


def test_a_plan_changes_the_cv_in_one_step(studio: Studio) -> None:
    studio.add_vacancy("Engineer, Northern Rail", VACANCY)
    studio.add(line(studio, BULLET)["start"], BULLET, "bullet", "Second line")
    before = studio.cv_path.read_text(encoding="utf-8")
    general = studio.general_cv.read_text(encoding="utf-8")
    studio.ai.answers = [
        Rework(
            lines=[
                idea(studio, "drop", BULLET),
                idea(studio, "first", "Second line"),
                idea(studio, "new", BULLET, "Warns 3 harbours"),
                idea(studio, "drop", "Projects"),  # a heading always stays
            ]
        )
    ]
    studio.whole.rework("fit")
    assert studio.cv_path.read_text(encoding="utf-8") == before
    assert [proposal["kind"] for proposal in plan(studio)] == ["drop", "first", "new"]
    use_all(studio)
    texts = [found["text"] for found in studio.state()["lines"]]
    assert BULLET not in texts and "Projects" in texts
    assert texts.index("Second line") < texts.index("Warns 3 harbours")
    assert line(studio, "Warns 3 harbours")["unsure"] == ["3"]
    assert plan(studio) == []
    assert studio.general_cv.read_text(encoding="utf-8") == general
    studio.undo()
    assert studio.cv_path.read_text(encoding="utf-8") == before


def test_a_proposal_can_be_skipped(studio: Studio) -> None:
    studio.ai.answers = [Rework(lines=[idea(studio, "change", BULLET, "Shorter")])]
    studio.whole.rework("cut")
    studio.whole.skip(plan(studio)[0]["id"])
    assert plan(studio) == []
    with pytest.raises(ValueError, match="open a vacancy"):
        studio.whole.rework("fit")
    with pytest.raises(ValueError, match="does not exist"):
        studio.whole.rework("other")


def test_words_of_the_vacancy_that_are_not_on_the_cv(studio: Studio) -> None:
    assert studio.state()["whole"]["words"] == []
    studio.knowledge.save("Pipelines", "work", "Runs on Airflow.")
    studio.add_vacancy("Engineer, Northern Rail", VACANCY)
    words = {found["word"]: found["known"] for found in studio.state()["whole"]["words"]}
    assert words == {"Airflow": True, "Python": False, "ISO 27001": False}


def test_a_name_starts_with_a_capital_inside_a_sentence() -> None:
    text = "Data Engineer, Rail\n\nKnowledge of Azure Databricks. Experience with dbt, SQL."
    assert missing_words(text, "sql") == ["Azure Databricks", "dbt"]


def test_practise_an_answer(studio: Studio) -> None:
    studio.add_vacancy("Engineer, Northern Rail", VACANCY)
    asked = LikelyQuestion(
        question="Why us?",
        why="Interest",
        weak_point=False,
        card="",
        answer="Be honest",
        guesses=[],
    )
    said = Feedback(good="Clear", better="Name the project", follow_up="And then?")
    studio.ai.answers = [Preparation(questions=[asked]), said]
    studio.prepare()
    studio.practise("Why us?", "Call me at jamie@example.com, I like trains")
    assert "I like trains" in studio.ai.asked[-1]
    assert "jamie@example.com" not in studio.ai.asked[-1]
    [question] = studio.state()["preparation"]["questions"]
    assert question["feedback"]["better"] == "Name the project"


def test_what_was_sent_stays_as_it_was(studio: Studio) -> None:
    studio.add_vacancy("Engineer, Northern Rail", VACANCY)
    studio.save_letter("Dear reader")
    name = studio.vacancy
    studio.set_status(name, "sent")
    [vacancy] = studio.state()["vacancies"]
    assert vacancy["sent"] and vacancy["sentLetter"]
    sent = studio.vacancies.sent_path(studio.cv_path, "cv")
    before = sent.read_bytes()
    studio.change(line(studio, BULLET)["start"], BULLET, "Changed after sending")
    studio.set_status(name, "interview")
    assert sent.read_bytes() == before


def test_a_next_step(studio: Studio) -> None:
    studio.add_vacancy("Engineer, Northern Rail", VACANCY)
    studio.vacancies.set_next(studio.vacancy, " Call  them ", "2027-01-04")
    [vacancy] = studio.state()["vacancies"]
    assert vacancy["next"] == {"text": "Call them", "date": "2027-01-04"}
    with pytest.raises(ValueError):
        studio.vacancies.set_next(studio.vacancy, "Call", "tomorrow")
    studio.vacancies.set_next(studio.vacancy, "", "")
    assert studio.state()["vacancies"][0]["next"] is None
