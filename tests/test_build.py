import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cvbuilder import render
from cvbuilder.cli import app
from cvbuilder.document import Block, Span, parse
from cvbuilder.facts import numbers_in, unknown_numbers

DATA = Path(__file__).parent / "data"


@pytest.fixture
def cv(tmp_path: Path) -> Path:
    """A fictional CV in its own folder, below the facts, as for a vacancy."""
    shutil.copy(DATA / "facts.md", tmp_path)
    folder = tmp_path / "vacancies" / "acme"
    folder.mkdir(parents=True)
    return Path(shutil.copy(DATA / "cv.md", folder))


def test_build_writes_pdf_and_image(cv: Path) -> None:
    result = CliRunner().invoke(app, ["build", str(cv)])
    assert result.exit_code == 0, result.output
    assert (cv.parent / "Jamie de Vries - CV.pdf").read_bytes().startswith(b"%PDF")
    assert cv.with_suffix(".png").exists()


def test_build_flags_a_number_that_is_not_in_the_facts(cv: Path) -> None:
    cv.write_text(cv.read_text(encoding="utf-8").replace("120", "500"), encoding="utf-8")
    result = CliRunner().invoke(app, ["build", str(cv)])
    assert result.exit_code == 1
    assert "500 in: Built the central stock report" in result.output


def test_build_without_facts_is_refused(tmp_path: Path) -> None:
    lonely = Path(shutil.copy(DATA / "cv.md", tmp_path))
    result = CliRunner().invoke(app, ["build", str(lonely)])
    assert result.exit_code == 1
    assert "no facts.md" in result.output


def test_long_cv_gets_a_smaller_font_and_too_long_is_refused() -> None:
    bullet = Block("bullet", [Span("Did a thing")])
    head = parse("# Jamie\n\n## Work")
    pdf, _ = render.render(head + [bullet] * 48)  # does not fit at the largest size
    assert pdf.startswith(b"%PDF")
    with pytest.raises(render.LayoutError, match="cut text"):
        render.render(head + [bullet] * 200)


def test_text_missing_from_the_pdf_is_reported() -> None:
    blocks = parse("# Jamie\n\n- Built a **report**")
    assert render.missing_text(blocks, "Jamie Built a report") == []
    assert render.missing_text(blocks, "Jamie Built a") == ["report"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("almost 2,000 analysts", {"2000"}),
        ("bijna 2.000 analisten", {"2000"}),
        ("cijfer 7,8", {"7.8"}),
        ("T5 and DP-600", set()),
        ("from 9 to 2.", {"9", "2"}),
    ],
)
def test_numbers_in(text: str, expected: set[str]) -> None:
    assert numbers_in(text) == expected


def test_unknown_numbers_names_the_line() -> None:
    blocks = parse("- 5 reports\n- 7 users")
    assert unknown_numbers(blocks, "There are 5 reports.") == [("7", "7 users")]
