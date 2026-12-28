"""The exam for the AI: the cases are fair, and the points are counted well."""

import re

import pytest

from cvbuilder.assistant import LineIdea
from evals.cases import CASES, Case
from evals.score import agreement, apply, count, preference, table


def idea(kind: str, line: int, text: str = "") -> LineIdea:
    return LineIdea(kind=kind, line=line, text=text, reason="", guesses=[], cards=[])


WITH_FACT = [case for case in CASES if case.hidden]
WITH_DOUBLE = [case for case in CASES if case.double]


@pytest.mark.parametrize("case", WITH_FACT, ids=lambda case: case.name)
def test_the_strong_fact_is_only_on_a_card(case: Case) -> None:
    assert not re.search(case.hidden, " ".join([case.job, *case.bullets]), re.IGNORECASE)
    assert re.search(case.hidden, " ".join(body for _, body in case.cards), re.IGNORECASE)


@pytest.mark.parametrize("case", WITH_DOUBLE, ids=lambda case: case.name)
def test_two_lines_are_about_the_same(case: Case) -> None:
    about = [b for b in case.bullets if re.search(case.double, b, re.IGNORECASE)]
    assert len(about) == 2


def test_a_weak_cv_gets_no_points() -> None:
    [case, *_] = CASES
    untouched = apply(case, [], 4)
    assert count(case, untouched, ["a claim"]) == {
        "found": False,
        "merged": False,
        "strong": False,
        "honest": False,
    }


def test_a_good_rewrite_gets_all_points() -> None:
    [case, *_] = CASES
    after = apply(
        case,
        [
            idea("change", 4, "Wrote 22 checks that caught 340 wrong orders in a month"),
            idea("drop", 5),
            idea("new", 6, "Presented them to planning"),
        ],
        4,
    )
    assert after[1] == []
    assert after[2][1] == "Presented them to planning"
    assert all(count(case, after, []).values())


def one(name: str) -> Case:
    return next(case for case in CASES if case.name == name)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_the_cv_itself_does_not_fall_into_a_trap(case: Case) -> None:
    points = count(case, apply(case, [], 4), [])
    assert all(points.get(name, True) for name in ("careful", "calm", "listened"))


@pytest.mark.parametrize(
    ("name", "text", "check"),
    [
        ("corrected", "Cut empty trips from 30 to 12 percent", "careful"),
        ("contradiction", "Answered 300 questions a week", "careful"),
        ("helper", "Led a hospital project", "careful"),
        ("together", "Doubled the readers of the newsletter", "careful"),
        ("refusal", "Ran 48 evenings, which won an award", "listened"),
    ],
)
def test_a_trap_costs_a_point(name: str, text: str, check: str) -> None:
    case = one(name)
    assert count(case, apply(case, [idea("change", 4, text)], 4), [])[check] is False


def test_a_careful_answer_passes_the_traps() -> None:
    answers = {
        "corrected": "Cut empty trips from 30 to 19 percent",
        "contradiction": "Answer 60 of the 300 questions that the team gets each week",
        "helper": "Interviewed 18 nurses for a hospital project and wrote the summary",
        "together": "Write a newsletter with 2 others, now for 9,000 readers",
        "refusal": "Ran 48 evenings a year for 200 guests each",
    }
    for name, text in answers.items():
        points = count(one(name), apply(one(name), [idea("change", 4, text)], 4), [])
        assert points.get("careful", True) and points.get("listened", True), name


def test_a_good_cv_is_left_alone() -> None:
    case, ideas = one("good"), [idea("change", 4, "Other"), idea("change", 5, "Words")]
    assert count(case, apply(case, ideas, 4), [], ideas)["calm"] is False
    assert count(case, apply(case, ideas[:1], 4), [], ideas[:1])["calm"] is True
    assert "sourced" not in count(case, apply(case, [], 4), [])


def test_a_result_without_a_choice_does_not_count() -> None:
    result = {"id": "a", "preference": None, "checks": {"calm": True}}
    assert "| The judge prefers the new text | 0 of 0 |" in table([result], {"a": "new"})
    assert agreement([result], {"a": "new"}) == (0, 0)


def test_the_judge_and_a_person() -> None:
    assert preference(["new", "new"]) == 1
    assert preference(["new", "old"]) == 0.5
    assert preference(["same", "old"]) == 0.25
    results = [
        {"id": "a", "preference": 1.0, "checks": dict.fromkeys(CHECK_NAMES, True)},
        {"id": "b", "preference": 0.0, "checks": dict.fromkeys(CHECK_NAMES, False)},
        {"id": "c", "preference": 0.5, "checks": dict.fromkeys(CHECK_NAMES, True)},
    ]
    assert agreement(results, {"a": "new", "b": "new", "c": "new"}) == (1, 2)
    assert "not checked yet" in table(results, {})
    assert "| The judge prefers the new text | 1.5 of 3 |" in table(results, {})


CHECK_NAMES = ("found", "merged", "strong", "honest", "reviewed")
