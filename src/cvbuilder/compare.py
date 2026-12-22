"""Compare two versions of a CV: line by line, or blind as two unnamed images."""

import random
from dataclasses import dataclass
from pathlib import Path

from cvbuilder.spec import CvSpec, Line


@dataclass(frozen=True)
class Change:
    where: str
    old: str | None  # None: the line is new
    new: str | None  # None: the line was removed


def changes(old: CvSpec, new: CvSpec) -> list[Change]:
    """Pair the lines that differ. Lines about the same facts belong together."""
    old_lines, new_lines = old.lines(), new.lines()
    old_keys = {(line.where, line.text) for line in old_lines}
    new_keys = {(line.where, line.text) for line in new_lines}
    removed = [line for line in old_lines if (line.where, line.text) not in new_keys]
    added = [line for line in new_lines if (line.where, line.text) not in old_keys]

    result: list[Change] = []
    for line in added:
        match = _closest(line, removed)
        if match:
            removed.remove(match)
        result.append(Change(line.where, match.text if match else None, line.text))
    return result + [Change(line.where, line.text, None) for line in removed]


def _closest(line: Line, candidates: list[Line]) -> Line | None:
    """The candidate in the same entry that shares most sources with `line`, if any."""
    related = [
        candidate
        for candidate in candidates
        if candidate.where == line.where and candidate.sources & line.sources
    ]
    return max(related, key=lambda other: len(other.sources & line.sources), default=None)


def write_blind(old_png: bytes, new_png: bytes, folder: Path, rng: random.Random) -> None:
    """Save both versions as A.png and B.png in random order; key.txt tells which is which."""
    versions = [("old", old_png), ("new", new_png)]
    rng.shuffle(versions)
    folder.mkdir(parents=True, exist_ok=True)
    for letter, (_, image) in zip("AB", versions, strict=True):
        (folder / f"{letter}.png").write_bytes(image)
    key = "\n".join(f"{letter} = {name}" for letter, (name, _) in zip("AB", versions, strict=True))
    (folder / "key.txt").write_text(key + "\n", encoding="utf-8")
