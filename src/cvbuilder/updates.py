"""Finds what changed in a CV after another one was copied from it.

Every line remembers its earlier wordings. When the copy still has one of those, the line changed
in the original only, so the new wording can be offered. A line that was rewritten in the copy is
left alone, because that was done for the vacancy.
"""

import hashlib
from dataclasses import dataclass
from typing import Any

from cvbuilder.lines import Line

Entry = dict[str, Any]


@dataclass(frozen=True)
class Update:
    """A line of the original that the copy could get. `before` is empty when the line is new."""

    before: str
    after: str
    kind: str
    below: str
    guesses: list[str]

    @property
    def id(self) -> str:
        """A short name for the page."""
        return short_id(self.before, self.after)


def short_id(*texts: str) -> str:
    """The same texts always get the same id."""
    return hashlib.sha256("\n".join(texts).encode()).hexdigest()[:12]


def entry_of(entries: list[Entry], text: str) -> Entry:
    """What the studio remembers about a line, or nothing."""
    return next((entry for entry in entries if entry["line"] == text), {})


def wordings(entries: list[Entry], text: str) -> set[str]:
    """A line and all other wordings it has or had."""
    return {text, *(option["text"] for option in entry_of(entries, text).get("options", []))}


def find_updates(
    original: list[Line],
    entries: list[Entry],
    copy: list[Line],
    start: list[str] | None,
    skipped: list[str],
) -> list[Update]:
    """What could change in the copy. `start` is the text it began with, if that is known."""
    here = {line.text for line in copy}
    still_there = {line.text for line in original}
    found = []
    below = ""  # the line in the copy that matches the last line we passed
    for line in original:
        known = wordings(entries, line.text)
        old = next((c.text for c in copy if c.kind == line.kind and c.text in known), "")
        if line.text in here:
            below = line.text
            continue
        guesses = entry_of(entries, line.text).get("unsure", [])
        if old and old not in still_there:
            found.append(Update(old, line.text, line.kind, below, guesses))
        elif not old and start is not None and below and not known & set(start):
            found.append(Update("", line.text, line.kind, below, guesses))
        below = old or below
    return [update for update in found if update.id not in skipped]
