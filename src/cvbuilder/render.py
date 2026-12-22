"""Turn a CV spec and the fact base into a one-page PDF with Typst."""

import io
import json
import unicodedata
from itertools import groupby
from pathlib import Path
from typing import Any

import typst
import yaml
from pypdf import PdfReader

from cvbuilder.models import FactBase
from cvbuilder.spec import CvSpec, SpecEntry

TEMPLATES_DIR = Path(__file__).parents[2] / "templates"


class PageCountError(ValueError):
    """The CV does not fit on exactly one page."""


class UnreadableTextError(ValueError):
    """Text on the CV cannot be read back from the PDF, so recruitment software would miss it."""


def load_labels(language: str) -> dict[str, Any]:
    labels = yaml.safe_load((TEMPLATES_DIR / "labels.yaml").read_text(encoding="utf-8"))
    return labels[language]


def format_month(value: str, labels: dict[str, Any]) -> str:
    year, month = value.split("-")
    return f"{labels['months'][int(month) - 1]} {year}"


def format_period(start: str | None, end: str | None, labels: dict[str, Any]) -> str:
    if start is None:
        return ""
    last = format_month(end, labels) if end else labels["present"]
    return f"{format_month(start, labels)} – {last}"


def _short_url(url: str) -> str:
    return url.removeprefix("https://").removeprefix("www.").rstrip("/")


def _contact_items(facts: FactBase) -> list[dict[str, str | None]]:
    contact = facts.person.contact
    items: list[dict[str, str | None]] = []
    if contact.city:
        items.append({"text": contact.city, "url": None})
    if contact.phone:
        items.append({"text": contact.phone, "url": None})
    if contact.email:
        items.append({"text": contact.email, "url": f"mailto:{contact.email}"})
    # Profile URLs are long, so show a clickable name instead.
    for name, url in (("LinkedIn", contact.linkedin), ("GitHub", contact.github)):
        if url:
            items.append({"text": name, "url": url})
    if contact.website:
        items.append({"text": _short_url(contact.website), "url": contact.website})
    return items


def _bullets(item: SpecEntry) -> list[dict[str, str | None]]:
    return [{"label": bullet.label, "text": bullet.text} for bullet in item.bullets]


def build_context(spec: CvSpec, facts: FactBase) -> dict[str, Any]:
    """Look up names and dates in the fact base; the result is plain data for the template."""
    labels = load_labels(spec.language)
    words = labels["words"]
    entries = {entry.id: entry for entry in facts.entries()}

    # Consecutive roles at one employer share a heading, so a promotion is easy to see.
    employers = []
    for org, group in groupby(spec.experience, key=lambda item: entries[item.ref].org):
        items = list(group)
        roles = [
            {
                "role": entries[item.ref].role,
                "tools": ", ".join(item.tools),
                "period": format_period(entries[item.ref].start, entries[item.ref].end, labels),
                "bullets": _bullets(item),
            }
            for item in items
        ]
        first = entries[items[0].ref]
        employers.append(
            {"org": org, "team": first.team, "location": first.location, "roles": roles}
        )

    projects = [
        {
            "name": entries[item.ref].name,
            "url": entries[item.ref].link,
            "link": _short_url(entries[item.ref].link or ""),
            "tools": ", ".join(item.tools),
            "bullets": _bullets(item),
        }
        for item in spec.projects
    ]
    education = [
        {
            "degree": entries[item.ref].degree,
            "school": entries[item.ref].school,
            "grade": f"{labels['grade']} {entries[item.ref].grade}" if item.show_grade else "",
            "period": format_period(entries[item.ref].start, entries[item.ref].end, labels),
            "bullets": _bullets(item),
        }
        for item in spec.education
    ]
    skills = [{"label": line.label, "text": ", ".join(line.items)} for line in spec.skills]
    if facts.languages:
        spoken = [
            f"{words.get(item.language, item.language)} "
            f"({words.get(item.level, item.level).lower()})"
            for item in facts.languages
        ]
        skills.append({"label": labels["languages"], "text": ", ".join(spoken)})
    return {
        "language": spec.language,
        "name": facts.person.name,
        "contact": _contact_items(facts),
        "titles": labels["sections"],
        "sections": spec.sections,
        "profile": spec.profile.text if spec.profile else "",
        "experience": employers,
        "projects": projects,
        "education": education,
        "courses": [entries[ref].name for ref in spec.courses],
        "skills": skills,
    }


def _compile(context: dict[str, Any], **options: Any) -> bytes:
    # Bundled fonts only, so the result is the same on every machine.
    fonts = typst.Fonts(include_system_fonts=False)
    return typst.compile(
        str(TEMPLATES_DIR / "classic.typ"),
        font_paths=fonts,
        sys_inputs={"data": json.dumps(context)},
        **options,
    )


def render_pdf(spec: CvSpec, facts: FactBase) -> bytes:
    """Render the CV; raise an error when it is not exactly one page of readable text."""
    pdf = _compile(build_context(spec, facts))
    pages = PdfReader(io.BytesIO(pdf)).pages
    if len(pages) != 1:
        raise PageCountError(
            f"the CV is {len(pages)} pages, but must be exactly 1: cut some content"
        )
    if unreadable := missing_text(spec, facts, pages[0].extract_text()):
        raise UnreadableTextError(f"not readable as text in the PDF: {'; '.join(unreadable)}")
    return pdf


def _squash(text: str) -> str:
    """Drop whitespace and undo ligatures, which differ between the source and the PDF."""
    return "".join(unicodedata.normalize("NFKC", text).split())


def missing_text(spec: CvSpec, facts: FactBase, pdf_text: str) -> list[str]:
    """Lines that applicant tracking software could not read from the PDF."""
    readable = _squash(pdf_text)
    expected = [facts.person.name, *(line.text for line in spec.lines())]
    return [text for text in expected if _squash(text) not in readable]


def render_png(spec: CvSpec, facts: FactBase) -> bytes:
    return _compile(build_context(spec, facts), format="png", ppi=144.0)
