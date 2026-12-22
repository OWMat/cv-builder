from pathlib import Path

import pytest
from pydantic import ValidationError

from cvbuilder import grounding, render, store
from cvbuilder.models import FactBase
from cvbuilder.spec import Bullet, CvSpec

EXAMPLES = Path(__file__).parents[1] / "examples"


@pytest.fixture
def facts() -> FactBase:
    return store.load_facts(EXAMPLES / "facts.yaml")


@pytest.fixture
def spec() -> CvSpec:
    return store.load_spec(EXAMPLES / "cvs" / "general.en.yaml")


def test_example_is_grounded(spec: CvSpec, facts: FactBase) -> None:
    assert grounding.check(spec, facts) == []


def test_wrong_number_is_caught(spec: CvSpec, facts: FactBase) -> None:
    spec.experience[0].bullets[0].text = "One report for 60 warehouses"
    assert grounding.check(spec, facts) == [
        "harbour-medior-analyst: number 60 is not in its sources"
    ]


def test_wrong_number_in_label_is_caught(spec: CvSpec, facts: FactBase) -> None:
    spec.education[0].bullets[0].label = "Thesis (9.5)"
    assert grounding.check(spec, facts) == ["msc-data-science: number 9.5 is not in its sources"]


def test_source_from_another_role_is_caught(spec: CvSpec, facts: FactBase) -> None:
    spec.experience[0].bullets[0].sources = ["harbour-delay-pipeline"]
    assert "unknown source" in grounding.check(spec, facts)[0]


def test_unknown_skill_and_tool_are_caught(spec: CvSpec, facts: FactBase) -> None:
    spec.skills[0].items.append("Rust")
    spec.projects[0].tools.append("Kafka")
    problems = grounding.check(spec, facts)
    assert any("Rust" in problem for problem in problems)
    assert any("Kafka" in problem for problem in problems)


def test_bullet_without_source_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Bullet(text="Saved the company", sources=[])


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("almost 2,000 analysts", {"2000"}),
        ("bijna 2.000 analisten", {"2000"}),
        ("grade 7.8", {"7.8"}),
        ("cijfer 7,8", {"7.8"}),
        ("T5 and DP-600", set()),
        ("from 9 to 2.", {"9", "2"}),
    ],
)
def test_numbers_in(text: str, expected: set[str]) -> None:
    assert grounding.numbers_in(text) == expected


def test_period_is_localised() -> None:
    assert render.format_period("2024-03", None, render.load_labels("nl")) == "mrt 2024 – heden"
    assert render.format_period("2024-03", "2024-05", render.load_labels("en")) == (
        "Mar 2024 – May 2024"
    )


def test_roles_at_one_employer_are_grouped(spec: CvSpec, facts: FactBase) -> None:
    employers = render.build_context(spec, facts)["experience"]
    assert len(employers) == 1
    assert [role["role"] for role in employers[0]["roles"]] == [
        "Medior Data Analyst",
        "Junior Data Analyst",
    ]
    assert [role["tools"] for role in employers[0]["roles"]] == ["Power BI, SQL", ""]


@pytest.mark.parametrize("language", ["en", "nl"])
def test_example_fits_one_page(spec: CvSpec, facts: FactBase, language: str) -> None:
    spec.language = language
    assert render.render_pdf(spec, facts).startswith(b"%PDF")


def test_too_long_cv_is_refused(spec: CvSpec, facts: FactBase) -> None:
    spec.experience[0].bullets *= 60
    with pytest.raises(render.PageCountError, match="cut some content"):
        render.render_pdf(spec, facts)


def test_profile_links_show_a_name_and_keep_the_url(spec: CvSpec, facts: FactBase) -> None:
    contact = render.build_context(spec, facts)["contact"]
    assert {"text": "GitHub", "url": "https://github.com/example"} in contact


def test_short_tool_name_does_not_match_inside_a_word(spec: CvSpec, facts: FactBase) -> None:
    spec.projects[0].tools.append("R")  # the facts mention "Rotterdam", not the language R
    assert grounding.check(spec, facts) == ["tide-tracker: tool R is not in its facts"]


def test_notes_do_not_back_a_claim(spec: CvSpec, facts: FactBase) -> None:
    facts.projects[0].notes = "Never mention Kafka."
    spec.projects[0].tools.append("Kafka")
    assert grounding.check(spec, facts) == ["tide-tracker: tool Kafka is not in its facts"]


def test_text_missing_from_the_pdf_is_reported(spec: CvSpec, facts: FactBase) -> None:
    complete = " ".join([facts.person.name, *(line.text for line in spec.lines())])
    assert render.missing_text(spec, facts, complete) == []
    assert render.missing_text(spec, facts, complete.replace("container", "")) != []


def test_each_application_gets_its_own_pdf_name() -> None:
    data = Path("personal")
    assert store.output_path(data / "cvs/general.en.yaml", data).name == "general.en.pdf"
    assert store.output_path(data / "applications/acme/cv.yaml", data).name == "acme.pdf"
    assert store.output_path(data / "applications/acme/cv.draft.yaml", data).name == (
        "acme.draft.pdf"
    )
