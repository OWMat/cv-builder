"""Schema for a CV spec: one CV, selected and phrased from the fact base."""

from typing import Literal

from pydantic import Field

from cvbuilder.models import FactId, StrictModel

Section = Literal["profile", "experience", "projects", "education", "courses", "skills"]


class Bullet(StrictModel):
    """A claim on the CV. `sources` are the fact IDs that back it."""

    text: str
    label: str | None = None  # shown in bold before the text
    sources: list[FactId] = Field(min_length=1)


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
