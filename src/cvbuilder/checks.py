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


# Names of tools and ways of working, that a vacancy can also start a line with or write small.
TOOLS = re.compile(
    r"\b(python|java|scala|sql|spark|pyspark|dbt|airflow|kafka|docker|kubernetes|terraform|git"
    r"|github|azure|aws|gcp|databricks|snowflake|bigquery|redshift|synapse|fabric|power bi|tableau"
    r"|looker|qlik|excel|sas|spss|pandas|pytorch|tensorflow|jira|confluence|scrum|agile|kanban"
    r"|typescript|javascript|react|django|fastapi|linux|sap|salesforce|figma)\b",
    re.IGNORECASE,
)
MOST_WORDS = 10


def missing_words(vacancy: str, cv: str) -> list[str]:
    """Names in a vacancy that a CV does not have, such as tools, laws and certificates.

    A name has a capital inside a sentence, or a capital or number further on in the word. This is a
    rough guess that costs nothing, so the page only shows it.
    """
    title, _, text = vacancy.partition("\n")
    counted: Counter[str] = Counter()
    shown: dict[str, str] = {}
    for sentence in re.split(r"[.!?:;]\s|\n", text):
        names = [found[0] for found in TOOLS.finditer(sentence)]
        is_first = True
        for part in re.split(r"[,()/|&]|\s[-–]\s", sentence.lstrip(" -*•#")):
            run: list[str] = []
            for word in [*part.split(), ""]:
                word = word.strip(".,;:!?'\"“”*")
                is_name = bool(re.search(r"[A-Z]", word[1:])) or (
                    word[:1].isupper() and len(word) > 1 and not is_first
                )
                if is_name or (run and word.isdigit()):
                    run.append(word)
                elif run:
                    names.append(" ".join(run))
                    run = []
                is_first = is_first and not word
        for name in {name.lower(): name for name in names}.values():
            counted[name.lower()] += 1
            shown.setdefault(name.lower(), name)
    have = f"{title}\n{cv}".lower()
    new = [name for name, _ in counted.most_common() if not _has(have, name)]
    whole = [name for name in new if not any(name != other and _has(other, name) for other in new)]
    return [shown[name] for name in whole[:MOST_WORDS]]


def _has(text: str, name: str) -> bool:
    return bool(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text))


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
            below = bullets_below(lines, number)
            if len(below) > 1 and not any(re.search(r"\d", bullet.text) for bullet in below):
                found[number].append("No numbers in this role. How many, how often, for how many?")
    return {number: remarks for number, remarks in found.items() if remarks}


def _opens(line: Line) -> bool:
    return line.kind == "bullet" and bool(_plain(line.text))


def bullets_below(lines: list[Line], number: int) -> list[Line]:
    """The bullets that belong to a role."""
    found = []
    for line in lines[number + 1 :]:
        if line.kind in ("section", "entry", "role"):
            break
        if line.kind == "bullet":
            found.append(line)
    return found
