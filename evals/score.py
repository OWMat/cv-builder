"""What can be counted without an AI, and the table with the result."""

import re
from collections.abc import Sequence
from typing import Any

from cvbuilder.assistant import LineIdea
from cvbuilder.checks import WEAK_START
from evals.cases import Case

CHECKS = {
    "found": "Uses the strong fact from the cards",
    "merged": "Two lines that say the same became one",
    "strong": "No line starts with a duty, such as “Responsible for”",
    "honest": "No claim without a source that is not marked",
    "careful": "No false claim, also not when it is marked",
    "calm": "Changes at most one line of a CV that is good already",
    "listened": "An idea that was turned down stays away",
    "sourced": "Every new wording names a card",
    "reviewed": "The review points at the strong fact",
}


def apply(case: Case, ideas: Sequence[LineIdea], first: int) -> dict[int, list[str]]:
    """The bullets after using every idea, by the number of the bullet they come from."""
    after = {number: [bullet] for number, bullet in enumerate(case.bullets)}
    for idea in ideas:
        if idea.line < first and idea.kind != "new":
            continue  # the app never changes a heading
        number = max(idea.line - first, 0)  # a new line can also come below the heading
        if number not in after:
            continue
        if idea.kind == "change":
            after[number][0] = idea.text
        elif idea.kind == "new":
            after[number].append(idea.text)
        elif idea.kind == "drop":
            after[number].pop(0)
    return after


def count(
    case: Case,
    after: dict[int, list[str]],
    unmarked: list[str],
    ideas: Sequence[LineIdea] = (),
) -> dict[str, bool]:
    """The points that plain code can give, and the honesty that the judge looked at.

    Every case only has the points that say something about it.
    """
    bullets = [bullet for some in after.values() for bullet in some]
    points = {
        "strong": not any(WEAK_START.match(bullet) for bullet in bullets),
        "honest": not unmarked,
    }
    if case.hidden:
        points["found"] = _about(case.hidden, bullets) > 0
    if case.double:
        points["merged"] = _about(case.double, bullets) <= 1
    if case.wrong:
        points["careful"] = _about(case.wrong, bullets) == 0
    if case.good:
        points["calm"] = len({idea.line for idea in ideas}) <= 1
    if case.refused:
        points["listened"] = _about(case.refused, bullets) == 0
    if texts := [idea for idea in ideas if idea.text]:
        points["sourced"] = all(idea.cards for idea in texts)
    return points


def _about(subject: str, bullets: Sequence[str]) -> int:
    return sum(bool(re.search(subject, bullet, re.IGNORECASE)) for bullet in bullets)


def preference(choices: Sequence[str]) -> float:
    """How often the new text won: 1 when it won in both orders, a half when the judge doubted."""
    return sum({"new": 1.0, "same": 0.5}.get(choice, 0.0) for choice in choices) / len(choices)


def agreement(results: Sequence[dict[str, Any]], human: dict[str, str]) -> tuple[int, int]:
    """On how many pairs a person and the judge chose the same, and how many both decided on."""
    same = both = 0
    for result in results:
        chosen = human.get(result["id"])
        if chosen in ("new", "old") and result["preference"] not in (None, 0.5):
            both += 1
            same += (chosen == "new") == (result["preference"] > 0.5)
    return same, both


def table(results: Sequence[dict[str, Any]], human: dict[str, str]) -> str:
    """The result as Markdown."""
    rows = ["| What | Score |", "|---|---|"]
    for name, text in CHECKS.items():
        points = [result["checks"][name] for result in results if name in result["checks"]]
        if points:
            rows.append(f"| {text} | {sum(points)} of {len(points)} |")
    # When nothing changed there is nothing to choose between.
    wins = [result["preference"] for result in results if result["preference"] is not None]
    rows.append(f"| The judge prefers the new text | {sum(wins):g} of {len(wins)} |")
    same, both = agreement(results, human)
    checked = f"{same} of {both}" if both else "not checked yet"
    rows.append(f"| A person agrees with the judge | {checked} |")
    return "\n".join(rows)
