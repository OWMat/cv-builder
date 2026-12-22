import subprocess
from pathlib import Path

import pytest

from cvbuilder.privacy import check_history, find_violations, load_terms, terms_from_facts

FACTS = {
    "person": {
        "name": "Jamie de Vries",
        "contact": {
            "email": "jamie@example.com",
            "city": "Utrecht",
            "linkedin": "https://www.linkedin.com/in/jamie-dv",
        },
    },
    "experience": [{"org": "Fictional Bank"}],
    "education": [{"school": "Example University"}],
}


def test_terms_include_name_surname_contact_and_organisations() -> None:
    terms = terms_from_facts(FACTS)
    assert {"Jamie de Vries", "Vries", "jamie@example.com", "Fictional Bank"} <= terms
    assert "Example University" in terms


def test_url_is_matched_without_scheme() -> None:
    assert "linkedin.com/in/jamie-dv" in terms_from_facts(FACTS)


def test_phone_is_matched_without_spaces() -> None:
    facts = {"person": {"name": "A B", "contact": {"phone": "06 12345678"}}}
    assert "0612345678" in terms_from_facts(facts)


def test_full_name_and_birth_date_variants_are_terms() -> None:
    facts = {
        "person": {
            "name": "Jamie Vries",
            "full_name": "Jamie Kim Vries",
            "birth_date": "1990-01-31",
        }
    }
    terms = terms_from_facts(facts)
    assert {"Jamie Kim Vries", "1990-01-31", "31-01-1990", "31/01/1990"} <= terms


def test_city_is_not_a_term() -> None:
    assert "Utrecht" not in terms_from_facts(FACTS)


def test_detects_term_case_insensitively() -> None:
    violations = find_violations("notes.md", "Worked at FICTIONAL BANK", {"Fictional Bank"})
    assert len(violations) == 1


def test_clean_file_passes() -> None:
    assert find_violations("src/x.py", "print('hello')", {"Fictional Bank"}) == []


def test_personal_dir_and_pdfs_are_always_blocked() -> None:
    assert find_violations("personal/facts.yaml", "", set())
    assert find_violations("output/cv.pdf", "", set())
    assert find_violations("examples/output/example.pdf", "", set()) == []


def test_load_terms_reads_extra_list_and_drops_short_terms(tmp_path: Path) -> None:
    (tmp_path / "privacy.txt").write_text("# comment\nColleague Name\nab\n", encoding="utf-8")
    assert load_terms(tmp_path) == {"Colleague Name"}


def test_history_scan_finds_deleted_files_and_commit_messages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def git(*args: str) -> None:
        identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
        subprocess.run(["git", *identity, *args], cwd=tmp_path, check=True, capture_output=True)

    git("init")
    note = tmp_path / "note.md"
    note.write_text("I work at Fictional Bank", encoding="utf-8")
    git("add", ".")
    git("commit", "-m", "Add note")
    note.unlink()
    git("add", ".")
    git("commit", "-m", "Remove note about Jamie de Vries")
    monkeypatch.chdir(tmp_path)

    found = check_history({"Fictional Bank", "Jamie de Vries"})
    assert {violation.path for violation in found} == {"note.md", "commit messages"}
