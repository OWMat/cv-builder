from pathlib import Path

import pytest
from typer.testing import CliRunner

from cvbuilder import approvals
from cvbuilder.cli import app
from cvbuilder.spec import CvSpec


@pytest.fixture
def spec() -> CvSpec:
    return CvSpec.model_validate(
        {
            "language": "en",
            "sections": ["profile", "projects"],
            "profile": {"text": "Analyst who builds reports.", "sources": ["report"]},
            "projects": [
                {
                    "ref": "tides",
                    "bullets": [
                        {"text": "Forecasts tides", "sources": ["model"]},
                        {"label": "Tests", "text": "Tested daily", "sources": ["tests"]},
                    ],
                }
            ],
        }
    )


def test_unchanged_approved_lines_pass(spec: CvSpec) -> None:
    approved = approvals.approve(spec, {}, ["profile", "tides:2"])
    assert approved == {
        "profile": ["Analyst who builds reports."],
        "tides": ["Tests: Tested daily"],
    }
    assert approvals.check(spec, approved) == []


def test_changed_and_removed_approved_lines_are_caught(spec: CvSpec) -> None:
    approved = approvals.approve(spec, {}, ["profile", "tides:1"])
    spec.profile.text = "Visionary analyst."
    del spec.projects[0].bullets[0]
    assert len(approvals.check(spec, approved)) == 2


def test_reordering_lines_is_allowed(spec: CvSpec) -> None:
    approved = approvals.approve(spec, {}, ["tides:1", "tides:2"])
    spec.projects[0].bullets.reverse()
    assert approvals.check(spec, approved) == []


def test_unknown_address_is_refused(spec: CvSpec) -> None:
    with pytest.raises(ValueError, match="tides:9"):
        approvals.approve(spec, {}, ["tides:9"])


def test_release_withdraws_exactly_one_approval(spec: CvSpec) -> None:
    approved = approvals.approve(spec, {}, ["tides:1", "tides:2"])
    remaining, released = approvals.release(approved, "Forecasts")
    assert released == "Forecasts tides"
    assert remaining == {"tides": ["Tests: Tested daily"]}
    with pytest.raises(ValueError, match="2 approved lines"):
        approvals.release(approved, "s")


def test_draft_is_held_to_the_approvals_of_the_cv_it_replaces() -> None:
    draft, final = Path("cvs/general.en.draft.yaml"), Path("cvs/general.en.yaml")
    assert approvals.approvals_path(draft) == approvals.approvals_path(final)


def test_cli_refuses_a_cv_with_a_changed_approved_line(tmp_path: Path) -> None:
    examples = Path(__file__).parents[1] / "examples"
    (tmp_path / "facts.yaml").write_bytes((examples / "facts.yaml").read_bytes())
    spec_path = tmp_path / "general.en.yaml"
    text = (examples / "cvs" / "general.en.yaml").read_text(encoding="utf-8")
    spec_path.write_text(text, encoding="utf-8")
    run = CliRunner().invoke

    assert run(app, ["approve", str(spec_path), "profile"]).exit_code == 0
    assert run(app, ["check", str(spec_path)]).exit_code == 0
    spec_path.write_text(text.replace("people use every week", "people love"), encoding="utf-8")
    assert run(app, ["check", str(spec_path)]).exit_code == 1
    assert run(app, ["release", str(spec_path), "every week"]).exit_code == 0
    assert run(app, ["check", str(spec_path)]).exit_code == 0
