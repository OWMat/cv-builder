"""The exam for the AI: the cases are fair, and the points are counted well."""

import re

import pytest

from cvbuilder.assistant import LineIdea
from evals.cases import CASES, Case
from evals.score import agreement, apply, count, preference, table


def idea(kind: str, line: int, text: str = "") -> LineIdea:
    return LineIdea(kind=kind, line=line, text=text, reason="", guesses=[])


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_the_strong_fact_is_only_on_a_card(case: Case) -> None:
    assert not re.search(case.hidden, " ".join([case.job, *case.bullets]), re.IGNORECASE)
    assert re.search(case.hidden, " ".join(body for _, body in case.cards), re.IGNORECASE)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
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
