"""Quick checks on the text of a CV, without an AI: free, instant and always on.

They only point at a line. Nothing is blocked, and the user can ignore every one of them.
"""

import re
from collections import Counter, defaultdict

from cvbuilder.lines import Line

WEAK_START = re.compile(
    r"(responsible for|helped|worked on|involved in|assisted|participated in|tasked with"
    r"|verantwoordelijk voor|meegewerkt aan|betrokken bij|geholpen|bijgedragen aan)\b",
    re.IGNORECASE,
)
FILLER = re.compile(
    r"\b(leverag(?:e|ed|ing)|spearheaded|passionate|robust|cutting-edge|synergy|results-driven"
    r"|team player|hard-?working|detail-oriented|go-getter|various|several|state-of-the-art"
    r"|gepassioneerd|gedreven|teamplayer|resultaatgericht|diverse|verschillende|enthousiaste?)\b",
    re.IGNORECASE,
)
EMAIL = re.compile(r"\S+@\S+\.\w+")
LONG = 230  # characters; about two and a half lines on paper
REPEATED = 3


def _plain(text: str) -> str:
    return text.replace("*", "").strip()


def _in_one_line(line: Line) -> list[str]:
    """What can be said about a line by itself."""
    found = []
    text = _plain(line.text)
    if line.kind == "bullet" and (start := WEAK_START.match(text)):
        found.append(f"“{start[0]}” hides what you did. Start with that, or with the result.")
    if words := {word.lower(): word for word in FILLER.findall(text)}:
        listed = ", ".join(f"“{word}”" for word in words.values())
        found.append(f"{listed} could be on any CV. Say it more exactly, or leave it out.")
    if line.kind == "bullet" and len(text) > LONG:
        found.append("This is long for one bullet. Cut it, or make it two.")
    return found


def check(lines: list[Line]) -> dict[int, list[str]]:
    """Remarks per line, by its number."""
    found: dict[int, list[str]] = defaultdict(list)
    first = next((n for n, line in enumerate(lines) if line.kind == "section"), len(lines))
    if lines and not any(EMAIL.search(line.text) for line in lines[:first]):
        found[0].append("There is no email address at the top.")
    openings = Counter(
        _plain(line.text).split()[0].lower() for line in lines[first:] if _opens(line)
    )
    dated = any(line.kind == "role" and "||" in line.text for line in lines)
    for number, line in enumerate(lines[first:], start=first):
        found[number] += _in_one_line(line)
        if _opens(line):
            word = _plain(line.text).split()[0]
            if openings[word.lower()] >= REPEATED and len(word) > 3 and not word.endswith(":"):
                found[number].append(f"{openings[word.lower()]} bullets start with “{word}”.")
        if line.kind == "role":
            if dated and "||" not in line.text:
                found[number].append("This role has no dates.")
            below = _bullets_below(lines, number)
            if len(below) > 1 and not any(re.search(r"\d", bullet.text) for bullet in below):
                found[number].append("No numbers in this role. How many, how often, for how many?")
    return {number: remarks for number, remarks in found.items() if remarks}


def _opens(line: Line) -> bool:
    return line.kind == "bullet" and bool(_plain(line.text))


def _bullets_below(lines: list[Line], number: int) -> list[Line]:
    """The bullets that belong to a role."""
    found = []
    for line in lines[number + 1 :]:
        if line.kind in ("section", "entry", "role"):
            break
        if line.kind == "bullet":
            found.append(line)
    return found
