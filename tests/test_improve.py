"""Improve my CV: one path, ideas that stay away, sources, and a second look at every claim."""

from collections.abc import Callable

import pytest

from cvbuilder.assistant import (
    Claim,
    Claims,
    FirstLook,
    Question,
    Questions,
    Rework,
    ReworkIdea,
    Suggestion,
    Suggestions,
)
from cvbuilder.lines import read
from cvbuilder.studio import Studio
from tests.conftest import BULLET, FakeClaude, line, no_answer

Make = Callable[..., Studio]
QUESTION = "How many people use the forecasts?"
BETTER = "Led the forecasts for 12 stations"


@pytest.fixture
def studio(make_studio: Make) -> Studio:
    return make_studio(FakeClaude())


def idea(studio: Studio, kind: str, text: str = "", **more: list[str]) -> ReworkIdea:
    found = read(studio.cv_path.read_text(encoding="utf-8"))
    number = next(n for n, x in enumerate(found) if x.text == BULLET)
    about = {"reason": "Clearer", "guesses": [], "cards": []} | more
    return ReworkIdea(kind=kind, line=number, text=text, **about)


def propose(studio: Studio, *ideas: ReworkIdea) -> list[dict]:
    studio.ai.answers = [Rework(lines=list(ideas))]
    studio.improve.propose()
    return proposals(studio)


def proposals(studio: Studio) -> list[dict]:
    return studio.state()["whole"]["plan"]["proposals"]


# --- One path -------------------------------------------------------------------------------------


def test_questions_then_proposals_then_a_fresh_look(studio: Studio) -> None:
    assert studio.state()["improve"] == {"step": "", "questions": []}
    before = studio.cv_path.read_text(encoding="utf-8")
    asked = [Question(question=QUESTION, why="Scale"), Question(question="Why?", why="Reason")]
    studio.ai.answers = [Questions(questions=asked)]
    studio.improve.ask()
    now = studio.state()["improve"]
    assert (now["step"], [q["question"] for q in now["questions"]]) == (
        "questions",
        [QUESTION, "Why?"],
    )

    note = studio.jobs.answer("", QUESTION, "About 40, ask jamie@example.com")
    assert studio.inbox.get(note.id).text.startswith("Question:")  # it is not about one job
    assert studio.jobs.skip("", "Why?") == ""
    assert studio.state()["improve"]["questions"] == []

    propose(studio, idea(studio, "change", "Forecasts for 40 people"))
    assert "About 40, ask [email]" in studio.ai.asked[-1]
    assert proposals(studio)[0]["guesses"] == []  # the 40 is known, because they said so
    assert studio.state()["improve"]["step"] == "proposals"
    assert studio.cv_path.read_text(encoding="utf-8") == before

    studio.ai.answers = [FirstLook(who="An analyst", sticks=[], doubts=[])]
    studio.improve.look()
    assert studio.state()["improve"]["step"] == "look"
    assert (proposals(studio), studio.state()["rejected"]) == ([], [])  # passed over, not rejected
    assert studio.state()["whole"]["stranger"]["who"] == "An analyst"


def test_a_question_is_not_asked_twice(studio: Studio) -> None:
    for _ in range(2):
        studio.ai.answers = [Questions(questions=[Question(question=QUESTION, why="Scale")])]
        studio.improve.ask()
        if studio.state()["improve"]["questions"]:
            studio.jobs.answer("", QUESTION, "About 40")
    assert studio.state()["improve"]["questions"] == []


def test_a_line_gets_one_change(studio: Studio) -> None:
    ideas = [idea(studio, "change", "Better"), idea(studio, "drop"), idea(studio, "new", "More")]
    assert [p["kind"] for p in propose(studio, *ideas)] == ["change", "new"]


def test_the_path_belongs_to_one_cv(studio: Studio) -> None:
    propose(studio, idea(studio, "change", "Better"))
    studio.add_vacancy("Engineer, Northern Rail", "Python")
    assert studio.state()["improve"]["step"] == ""


# --- Ideas that stay away -------------------------------------------------------------------------


def test_a_skipped_idea_does_not_come_back(studio: Studio) -> None:
    [change] = propose(studio, idea(studio, "change", BETTER))
    rejected = studio.whole.skip(change["id"])
    again = idea(studio, "change", f"{BETTER.lower()}.")  # the same words
    assert [p["kind"] for p in propose(studio, again, idea(studio, "drop"))] == ["drop"]
    assert f'Write: "{BETTER}"' in studio.ai.asked[-1]
    studio.rejected.allow(studio.cv_path, rejected)
    assert studio.state()["rejected"] == []
    assert len(propose(studio, again)) == 1


def test_a_line_that_should_stay_is_not_dropped_again(studio: Studio) -> None:
    [drop] = propose(studio, idea(studio, "drop"))
    studio.whole.skip(drop["id"])
    assert propose(studio, idea(studio, "drop")) == []
    assert len(propose(studio, idea(studio, "change", "Better"))) == 1


def test_what_is_not_true_goes_for_every_cv(studio: Studio) -> None:
    [first] = propose(studio, idea(studio, "change", BETTER))
    untrue = studio.whole.skip(first["id"])
    [second] = propose(studio, idea(studio, "change", "Only not here"))
    studio.whole.skip(second["id"])
    studio.rejected.explain(studio.cv_path, untrue, "untrue")
    assert len(studio.state()["rejected"]) == 2
    studio.add_vacancy("Engineer, Northern Rail", "Python")
    [shared] = studio.state()["rejected"]
    assert (shared["text"], shared["why"]) == (BETTER, "untrue")
    assert "(not true)" in studio.rejected.for_ai(studio.cv_path)
    with pytest.raises(ValueError, match="reason"):
        studio.rejected.explain(studio.cv_path, untrue, "because")
    with pytest.raises(ValueError, match="not there"):
        studio.rejected.explain(studio.cv_path, "gone", "style")


# --- Sources and the second check -----------------------------------------------------------------


def test_sources_are_cards_that_the_ai_can_know(studio: Studio) -> None:
    studio.knowledge.save("Secret", "work", "Not for an AI.", private=True)
    cards = ["tide-tracker", "secret", "made-up", "tide-tracker"]
    [proposal] = propose(studio, idea(studio, "change", BETTER, cards=cards))
    assert proposal["cards"] == ["tide-tracker"]
    assert "Not for an AI." not in studio.ai.checked[-1]
    assert "jamie@example.com" not in studio.ai.checked[-1]


def test_a_claim_that_the_writer_did_not_mark(studio: Studio) -> None:
    claims = [Claim(line=0, claim="Led the forecasts"), Claim(line=9, claim="No such line")]
    studio.ai.claims = Claims(claims=claims)
    [proposal] = propose(studio, idea(studio, "change", BETTER, guesses=["Led"]))
    assert "(marked already: Led)" in studio.ai.checked[-1]
    assert proposal["guesses"] == ["Led the forecasts"]
    studio.whole.use([proposal["id"]])
    assert line(studio, BETTER)["unsure"] == ["Led the forecasts"]


def test_without_the_second_check_the_ideas_are_still_there(studio: Studio) -> None:
    studio.ai.claims = no_answer()
    [proposal] = propose(studio, idea(studio, "change", BETTER))
    assert proposal["checked"] is False


def test_nothing_to_check_costs_nothing(studio: Studio) -> None:
    propose(studio, idea(studio, "drop"))
    assert studio.ai.checked == []


def test_options_for_a_line_are_checked_too(studio: Studio) -> None:
    studio.ai.claims = Claims(claims=[Claim(line=0, claim="Led")])
    about = {"angle": "Bolder", "reason": "Stronger", "guesses": [], "cards": ["tide-tracker"]}
    studio.ai.answers = [Suggestions(options=[Suggestion(text=BETTER, **about)])]
    studio.suggest(line(studio, BULLET)["start"], BULLET, "")
    [option] = line(studio, BULLET)["options"]
    assert (option["guesses"], option["cards"], option["checked"]) == (
        ["Led"],
        ["tide-tracker"],
        True,
    )


def test_the_ai_is_not_asked_for_what_the_app_fills_in() -> None:
    schema = Rework.model_json_schema()["$defs"]["ReworkIdea"]
    assert "checked" not in schema["properties"]
    assert "cards" in schema["required"]
