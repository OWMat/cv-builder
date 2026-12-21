"""Schemas for the fact base, validated with Pydantic.

The fact base is the single source of truth: everything the user has done, with
stable IDs so that CV bullets can cite the facts they are based on.
"""

from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

# "2024-07": year and month. Month precision is all a CV needs.
YearMonth = Annotated[str, StringConstraints(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]
# Lowercase words joined by hyphens, e.g. "msc-thesis-model-comparison".
FactId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]


class StrictModel(BaseModel):
    """Reject unknown fields, so a typo in the YAML is an error instead of silently ignored."""

    model_config = ConfigDict(extra="forbid")


class Contact(StrictModel):
    email: str | None = None
    phone: str | None = None
    address: str | None = None  # street; on a CV only when asked for
    city: str | None = None
    linkedin: str | None = None
    github: str | None = None
    website: str | None = None


class Person(StrictModel):
    name: str  # the name shown on a CV
    full_name: str | None = None  # incl. middle names, for forms
    birth_date: date | None = None  # YYYY-MM-DD; never on a CV unless asked for
    contact: Contact = Contact()


class Achievement(StrictModel):
    """One concrete thing the user did. CV bullets are written from these."""

    id: FactId
    text: str
    details: list[str] = []
    metrics: dict[str, str | int | float] = {}
    skills: list[str] = []
    date: YearMonth | None = None


class Entry(StrictModel):
    """Base for anything with achievements. `notes` are for the agent, never shown on a CV."""

    notes: str | None = None


class Dated(Entry):
    start: YearMonth
    end: YearMonth | None = None  # None means "present"

    @model_validator(mode="after")
    def end_not_before_start(self) -> "Dated":
        if self.end is not None and self.end < self.start:  # "YYYY-MM" sorts as text
            raise ValueError(f"end {self.end} is before start {self.start}")
        return self


class EarlierRole(StrictModel):
    """A previous title within the same job, e.g. before a promotion."""

    role: str
    start: YearMonth
    end: YearMonth


class Experience(Dated):
    id: FactId
    org: str
    role: str  # current or last title
    team: str | None = None
    earlier_roles: list[EarlierRole] = []
    location: str | None = None
    summary: str | None = None
    achievements: list[Achievement] = []


class Education(Dated):
    id: FactId
    school: str
    degree: str
    location: str | None = None
    grade: str | None = None
    achievements: list[Achievement] = []


class Project(Entry):
    id: FactId
    name: str
    start: YearMonth | None = None
    end: YearMonth | None = None
    link: str | None = None
    summary: str | None = None
    skills: list[str] = []
    achievements: list[Achievement] = []


class Course(Entry):
    """A course or certificate taken outside a degree programme."""

    id: FactId
    name: str
    provider: str | None = None
    date: YearMonth | None = None
    achievements: list[Achievement] = []


class Language(StrictModel):
    language: str
    level: str


class FactBase(StrictModel):
    person: Person
    experience: list[Experience] = []
    education: list[Education] = []
    projects: list[Project] = []
    courses: list[Course] = []
    skills: dict[str, list[str]] = {}
    languages: list[Language] = []
    interests: list[str] = []
    open_questions: list[str] = Field(
        default=[], description="Facts still to confirm with the user; never shown on a CV."
    )

    def entries(self) -> list[Experience | Education | Project | Course]:
        return [*self.experience, *self.education, *self.projects, *self.courses]

    def achievements(self) -> dict[str, Achievement]:
        """All achievements, keyed by ID."""
        return {a.id: a for entry in self.entries() for a in entry.achievements}

    @model_validator(mode="after")
    def ids_are_unique(self) -> "FactBase":
        ids = [entry.id for entry in self.entries()]
        ids += [a.id for entry in self.entries() for a in entry.achievements]
        duplicates = sorted({i for i in ids if ids.count(i) > 1})
        if duplicates:
            raise ValueError(f"duplicate IDs in fact base: {', '.join(duplicates)}")
        return self
