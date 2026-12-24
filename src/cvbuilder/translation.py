"""Compares a CV with its translation, line by line.

A pair is a line and its translation, as they were when both said the same. When one of the two has
another text now, the other one may have to follow.
"""

import re
from dataclasses import dataclass

from cvbuilder.lines import Line
from cvbuilder.updates import Entry, short_id, wordings

Pair = tuple[str, str]
DUTCH = re.compile(r"\b(de|het|een|van|en|voor|met|naar|bij|op)\b", re.IGNORECASE)
ENGLISH = re.compile(r"\b(the|a|an|of|and|for|with|to|by|on)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Difference:
    """Something that is in the other version, and not here yet, or the other way around.

    The kind is "changed", "new" or "gone", seen from the other version.
    """

    kind: str
    other: str
    here: str
    line_kind: str
    below: str
    pair: Pair | None

    @property
    def id(self) -> str:
        """A short name for the page."""
        return short_id(self.kind, self.other, self.here)


def is_english(lines: list[Line]) -> bool:
    """Whether a CV is in English, judged by its small words."""
    text = " ".join(line.text for line in lines)
    return len(ENGLISH.findall(text)) > len(DUTCH.findall(text))


def find_differences(
    other: list[Line],
    other_entries: list[Entry],
    here: list[Line],
    here_entries: list[Entry],
    pairs: list[Pair],
) -> list[Difference]:
    """What to look at in this version. Every pair is (the text there, the text here).

    An empty text in a pair means that the user left the line out of that version on purpose.
    """

    def now_here(text: str) -> str:
        """The present wording of a line of this version."""
        if not text or any(line.text == text for line in here):
            return text
        return next((x.text for x in here if text in wordings(here_entries, x.text)), "")

    found, seen, below = [], set(), ""
    for line in other:
        known = wordings(other_entries, line.text)
        matches = [pair for pair in pairs if pair[0] in known]
        pair = next((pair for pair in matches if pair[0] == line.text), None)
        pair = pair or next(iter(matches), None)
        text = now_here(pair[1]) if pair else ""
        seen |= known
        if pair is None or (pair[0] != line.text and not text):
            found.append(Difference("new", line.text, "", line.kind, below, pair))
        elif pair[0] != line.text:
            found.append(Difference("changed", line.text, text, line.kind, below, pair))
        below = text or below
    for pair in pairs:
        if pair[0] and pair[0] not in seen and (text := now_here(pair[1])):
            found.append(Difference("gone", "", text, "", "", pair))
    return found
