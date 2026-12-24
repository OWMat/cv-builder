from cvbuilder.checks import check
from cvbuilder.lines import read

HEAD = "# Jamie\n\n[jamie@example.com](mailto:jamie@example.com)\n\n## Work\n\n"


def remarks(markdown: str) -> dict[str, list[str]]:
    lines = read(HEAD + markdown)
    return {lines[number].text: found for number, found in check(lines).items()}


def test_a_good_cv_gets_no_remarks() -> None:
    assert (
        remarks("#### Analyst || 2025\n\n- Built a report for 120 people\n- Trained 2 interns")
        == {}
    )


def test_weak_openings_and_filler_are_found_in_two_languages() -> None:
    found = remarks("- **Responsible for** various checks\n- Verantwoordelijk voor diverse taken")
    assert "Responsible for" in found["**Responsible for** various checks"][0]
    assert "various" in found["**Responsible for** various checks"][1]
    assert len(found["Verantwoordelijk voor diverse taken"]) == 2


def test_a_role_without_dates_or_numbers() -> None:
    found = remarks("#### Analyst || 2025\n\n- Made 2 things\n\n#### Intern\n\n- One\n- Two")
    assert found == {
        "Intern": [
            "This role has no dates.",
            "No numbers in this role. How many, how often, for how many?",
        ]
    }


def test_repeated_openings_and_long_bullets() -> None:
    found = remarks("- Built 1\n- Built 2\n- Built " + "a long story " * 20)
    assert found["Built 1"] == ["3 bullets start with “Built”."]
    assert any("long" in remark for remark in list(found.values())[2])


def test_a_missing_email_address() -> None:
    assert check(read("# Jamie\n\nRotterdam\n\n## Work\n")) == {
        0: ["There is no email address at the top."]
    }
