"""Grounding check: is every claim on a CV backed by the fact base?

This part is deterministic: sources must exist, and numbers and tools must match them.
Whether the wording itself is fair still needs a reader.
"""

import re

from cvbuilder.models import FactBase
from cvbuilder.spec import Bullet, CvSpec

# Standalone numbers such as 500, 2,000 or 7.5, but not the digits in "T5" or "DP-600".
NUMBER = re.compile(r"(?<![\w.,-])\d+(?:[.,]\d+)*(?!\w)")


def numbers_in(text: str) -> set[str]:
    """Numbers in a text, with thousands separators removed (2,000 and 2.000 become 2000)."""
    return {re.sub(r"[.,](?=\d{3}(?!\d))", "", n).replace(",", ".") for n in NUMBER.findall(text)}


def mentions(text: str, term: str) -> bool:
    """Whether a text names a term as a whole word, so "R" does not match "Report"."""
    return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text) is not None


def _check_bullet(where: str, bullet: Bullet, allowed: dict[str, str]) -> list[str]:
    unknown = [source for source in bullet.sources if source not in allowed]
    if unknown:
        return [f"{where}: unknown source for this entry: {', '.join(unknown)}"]
    source_text = " ".join(allowed[source] for source in bullet.sources)
    claim = f"{bullet.label or ''} {bullet.text}"
    missing = numbers_in(claim) - numbers_in(source_text)
    return [f"{where}: number {number} is not in its sources" for number in sorted(missing)]


def check(spec: CvSpec, facts: FactBase) -> list[str]:
    """Return every problem found; an empty list means the CV is grounded."""
    problems: list[str] = []
    # `notes` are instructions for the agent ("don't mention X"), so they never back a claim.
    all_texts = {entry.id: entry.model_dump_json(exclude={"notes"}) for entry in facts.entries()}
    all_texts |= {key: a.model_dump_json() for key, a in facts.achievements().items()}
    if spec.profile:
        problems += _check_bullet("profile", spec.profile, all_texts)

    kinds = {
        "experience": (spec.experience, facts.experience),
        "projects": (spec.projects, facts.projects),
        "education": (spec.education, facts.education),
    }
    for kind, (chosen, available) in kinds.items():
        by_id = {entry.id: entry for entry in available}
        for item in chosen:
            entry = by_id.get(item.ref)
            if entry is None:
                problems.append(f"{kind}: unknown entry {item.ref}")
                continue
            allowed = {a.id: a.model_dump_json() for a in entry.achievements}
            for bullet in item.bullets:
                problems += _check_bullet(item.ref, bullet, allowed)
            problems += [
                f"{item.ref}: tool {tool} is not in its facts"
                for tool in item.tools
                if not mentions(all_texts[entry.id], tool)
            ]

    course_ids = {course.id for course in facts.courses}
    problems += [f"courses: unknown entry {ref}" for ref in spec.courses if ref not in course_ids]
    known_skills = {skill for group in facts.skills.values() for skill in group}
    problems += [
        f"skills: {item} is not in the fact base"
        for line in spec.skills
        for item in line.items
        if item not in known_skills
    ]
    return problems
