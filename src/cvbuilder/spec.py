"""Schema for a CV spec: one CV, selected and phrased from the fact base."""

from dataclasses import dataclass
from typing import Literal

from pydantic import Field

from cvbuilder.models import FactId, StrictModel

Section = Literal["profile", "experience", "projects", "education", "courses", "skills"]


@dataclass(frozen=True)
class Line:
    """One written line of the CV, with an address such as "profile" or "some-project:2"."""

    where: str
    address: str
    text: str
    sources: frozenset[str]


class Bullet(StrictModel):
    """A claim on the CV. `sources` are the fact IDs that back it."""

    text: str
    label: str | None = None  # shown in bold before the text
    sources: list[FactId] = Field(min_length=1)

    def full_text(self) -> str:
        """Label and text as they read on the page, with line breaks from the YAML removed."""
        return " ".join(f"{self.label}: {self.text}".split() if self.label else self.text.split())


class SpecEntry(StrictModel):
    """An entry from the fact base. Names and dates are looked up through `ref`."""

    ref: FactId
    show_grade: bool = False
    tools: list[str] = []
    bullets: list[Bullet] = []


class SkillLine(StrictModel):
    label: str
    items: list[str]


class CvSpec(StrictModel):
    language: Literal["en", "nl"]
    sections: list[Section]
    profile: Bullet | None = None
    experience: list[SpecEntry] = []
    projects: list[SpecEntry] = []
    education: list[SpecEntry] = []
    courses: list[FactId] = []
    skills: list[SkillLine] = []

    def entries(self) -> list[SpecEntry]:
        return [*self.experience, *self.projects, *self.education]

    def lines(self) -> list[Line]:
        """Every line someone wrote (looked-up names and dates are not included)."""
        result = []
        if self.profile:
            profile = self.profile
            result.append(
                Line("profile", "profile", profile.full_text(), frozenset(profile.sources))
            )
        for entry in self.entries():
            for number, bullet in enumerate(entry.bullets, start=1):
                address = f"{entry.ref}:{number}"
                sources = frozenset(bullet.sources)
                result.append(Line(entry.ref, address, bullet.full_text(), sources))
        return result
