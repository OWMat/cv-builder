import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cvbuilder import render
from cvbuilder.cli import app
from cvbuilder.document import Block, Span, parse
from cvbuilder.settings import load_env, setting

DATA = Path(__file__).parent / "data"


def test_build_writes_the_pdf(tmp_path: Path) -> None:
    cv = Path(shutil.copy(DATA / "cv.md", tmp_path))
    result = CliRunner().invoke(app, ["build", str(cv)])
    assert result.exit_code == 0, result.output
    assert (tmp_path / "Jamie de Vries - CV.pdf").read_bytes().startswith(b"%PDF")


def test_build_explains_what_is_wrong(tmp_path: Path) -> None:
    (tmp_path / "cv.md").write_text("## No name", encoding="utf-8")
    result = CliRunner().invoke(app, ["build", str(tmp_path / "cv.md")])
    assert result.exit_code == 1
    assert "# Name" in result.output


def test_long_cv_gets_a_smaller_font_and_then_more_pages() -> None:
    bullet = Block("bullet", [Span("Did a thing")])
    head = parse("# Jamie\n\n## Work")
    small = render.render(head + [bullet] * 48)  # does not fit at the largest size
    assert (len(small.pages), small.warnings) == (1, [])
    long = render.render(head + [bullet] * 120)
    assert len(long.pages) > 1
    assert "pages" in long.warnings[0]


def test_text_missing_from_the_pdf_is_reported() -> None:
    blocks = parse("# Jamie\n\n- Built a **report**")
    assert render.missing_text(blocks, "Jamie Built a report") == []
    assert render.missing_text(blocks, "Jamie Built a") == ["report"]


def test_settings_come_from_the_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("ANTHROPIC_API_KEY", "WRITING_MODEL"):
        monkeypatch.setenv(name, "")  # restores the variable after the test
        monkeypatch.delenv(name)
    env = tmp_path / ".env"
    env.write_text(
        "# WRITING_MODEL=no\nWRITING_MODEL=\nANTHROPIC_API_KEY='abc'\n", encoding="utf-8"
    )
    load_env(env)
    assert setting("ANTHROPIC_API_KEY") == "abc"
    assert setting("WRITING_MODEL", "the default") == "the default"
