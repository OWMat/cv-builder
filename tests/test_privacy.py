import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cvbuilder.cli import app
from cvbuilder.privacy import (
    check_history,
    check_staged,
    find_violations,
    load_terms,
    without_contact,
)

TERMS = {"fictional bank", "jamie de vries"}


def git(folder: Path, *args: str) -> None:
    identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
    subprocess.run(["git", *identity, *args], cwd=folder, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    git(tmp_path, "init")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_terms_come_from_the_list_and_the_personal_files(tmp_path: Path) -> None:
    (tmp_path / "privacy.txt").write_text("# comment\nFictional  Bank\nab\n", encoding="utf-8")
    (tmp_path / "notes.md").write_text(
        "# Notes\njamie@example.com, 06 12345678, https://www.linkedin.com/in/jamie-dv/",
        encoding="utf-8",
    )
    (tmp_path / "cv.md").write_text("# Jamie de Vries\n", encoding="utf-8")
    assert load_terms(tmp_path) == {
        "fictional bank",
        "jamie@example.com",
        "12345678",
        "linkedin.com/in/jamie-dv",
        "jamie de vries",
    }


@pytest.mark.parametrize(
    "text", ["Worked at FICTIONAL BANK", "Worked at Fictional\nBank", "by Jamie  de Vries"]
)
def test_terms_are_found_despite_case_and_line_breaks(text: str) -> None:
    assert len(find_violations("notes.md", text, TERMS)) == 1


@pytest.mark.parametrize("phone", ["0612345678", "06-12 34 56 78", "+31 6 12345678"])
def test_phone_is_found_however_it_is_written(phone: str) -> None:
    assert find_violations("notes.md", phone, {"12345678"})


def test_term_in_a_file_name_is_found() -> None:
    assert find_violations("docs/Jamie de Vries.md", "", TERMS)


def test_clean_file_passes() -> None:
    assert find_violations("src/x.py", "print('hello')", TERMS) == []


def test_personal_folder_and_documents_are_always_blocked() -> None:
    assert find_violations("personal/notes.md", "", set())
    assert find_violations("output/cv.pdf", "", set())


@pytest.mark.parametrize("start", ["sk-ant-api03-", "sk-proj-", "AIza"])
def test_api_keys_are_blocked(start: str) -> None:
    assert find_violations("notes.md", f"KEY={start}{'a1B2' * 10}", set())
    assert find_violations(".env", "", set())
    assert not find_violations(".env.example", "ANTHROPIC_API_KEY=", set())


def test_staged_text_and_images_are_blocked(repo: Path) -> None:
    (repo / "note.md").write_text("I work at Fictional Bank", encoding="utf-8")
    (repo / "page.png").write_bytes(b"\x89PNG")
    (repo / "fine.md").write_text("Hello", encoding="utf-8")
    git(repo, "add", ".")
    assert {violation.path for violation in check_staged(TERMS)} == {"note.md", "page.png"}


def test_history_scan_finds_deleted_files_and_commit_messages(repo: Path) -> None:
    note = repo / "note.md"
    note.write_text("I work at Fictional Bank", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "Add note")
    note.unlink()
    git(repo, "add", ".")
    git(repo, "commit", "-m", "Remove note about Jamie de Vries")
    assert {violation.path for violation in check_history(TERMS)} == {"note.md", "commit messages"}


def test_check_refuses_when_there_is_nothing_to_search_for(repo: Path) -> None:
    result = CliRunner().invoke(app, ["privacy-check"])
    assert result.exit_code == 1
    assert "privacy.txt" in result.output


@pytest.mark.parametrize(
    "phone",
    ["06 00000000", "+31 (0)6 00 00 00 00", "(555) 010-0000", "555-010-0000", "010-0000000"],
)
def test_phone_numbers_are_taken_out(phone: str) -> None:
    assert without_contact(f"Call {phone}.") == "Call [phone]."


@pytest.mark.parametrize(
    "text",
    ["2018 - 2022", "09-2018 - 10-2022", "01/02/2018 - 03/04/2020", "2,000 days, 0.75", "2024"],
)
def test_dates_and_numbers_are_left_alone(text: str) -> None:
    assert without_contact(text) == text


def test_a_name_is_taken_out_however_it_is_written() -> None:
    text = "JAMIE  DE VRIES (Jamie Vries) at De Vries Ltd"
    assert without_contact(text, "Jamie de Vries") == "[name] ([name]) at De Vries Ltd"
