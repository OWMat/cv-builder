"""Choosing models and keys, as on the settings page."""

from pathlib import Path

import pytest

from cvbuilder import ai, settings
from cvbuilder.ai import AI
from cvbuilder.costs import Costs
from cvbuilder.models import AIError, refused

CLAUDE_KEY = "sk-ant-" + "test"
OPENAI_KEY = "sk-" + "test"


@pytest.fixture
def chooser(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AI:
    """An AI where every key works."""
    for provider in ai.CHECK:
        monkeypatch.setitem(ai.CHECK, provider, lambda key: None)
    return AI(Costs(tmp_path / "costs.json"))


def chosen(chooser: AI) -> list[str | None]:
    return [job["model"] for job in chooser.settings()["jobs"]]


def test_without_a_key_the_ai_is_off(chooser: AI) -> None:
    assert chooser.payment == ""
    with pytest.raises(AIError, match="Settings"):
        chooser.ready("write")


def test_a_first_key_gives_every_job_a_model(chooser: AI) -> None:
    chooser.save_key("claude", f" {CLAUDE_KEY}\n")
    opus, haiku = "claude/claude-opus-5-6", "claude/claude-haiku-5-5"
    assert chosen(chooser) == [opus, opus, haiku, haiku]
    assert f"ANTHROPIC_API_KEY={CLAUDE_KEY}\n" in settings.ENV_FILE.read_text(encoding="utf-8")


def test_one_company_writes_and_another_reviews(chooser: AI) -> None:
    chooser.save_key("claude", CLAUDE_KEY)
    chooser.save_key("openai", OPENAI_KEY)
    chooser.choose("review", "openai/gpt-6.2-sol")
    assert chosen(chooser)[:2] == ["claude/claude-opus-5-6", "openai/gpt-6.2-sol"]
    chooser.save_key("openai", "")  # without its key, the job goes back to a model that works
    assert chosen(chooser)[1] == "claude/claude-opus-5-6"
    with pytest.raises(ValueError, match="add a key"):
        chooser.choose("review", "openai/gpt-6.2-sol")


def test_keys_are_never_sent_to_the_page(chooser: AI) -> None:
    chooser.save_key("claude", CLAUDE_KEY)
    assert CLAUDE_KEY not in str(chooser.settings())


@pytest.mark.parametrize(
    ("provider", "key"),
    [("claude", OPENAI_KEY), ("openai", CLAUDE_KEY), ("google", CLAUDE_KEY), ("google", "a b")],
)
def test_a_key_in_the_wrong_box_is_not_sent(
    chooser: AI, monkeypatch: pytest.MonkeyPatch, provider: str, key: str
) -> None:
    monkeypatch.setitem(ai.CHECK, provider, lambda key: pytest.fail("the key was sent"))
    with pytest.raises(ValueError, match="key"):
        chooser.save_key(provider, key)
    assert not settings.ENV_FILE.exists()


@pytest.mark.parametrize(("status", "saved"), [(401, False), (400, False), (403, True)])
def test_a_key_is_checked_before_it_is_saved(
    chooser: AI, monkeypatch: pytest.MonkeyPatch, status: int, saved: bool
) -> None:
    def refuse(key: str) -> None:
        raise refused("ChatGPT", status)

    monkeypatch.setitem(ai.CHECK, "openai", refuse)
    if saved:
        chooser.save_key("openai", OPENAI_KEY)
    else:
        with pytest.raises(AIError, match="did not accept"):
            chooser.save_key("openai", OPENAI_KEY)
    assert chooser.is_available("openai") is saved


def test_the_plan_works_without_a_key_and_has_no_limit(
    chooser: AI, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("cvbuilder.claude_code.shutil.which", lambda name: "claude")
    chooser.set_limit(0)
    assert chooser.payment == "plan"
    assert chooser.ready("write").key == "plan/claude-opus-5-6"
    chooser.save_key("claude", CLAUDE_KEY)
    with pytest.raises(AIError, match="limit"):
        chooser.ready("write")


@pytest.mark.parametrize("dollars", [-1, float("nan"), float("inf")])
def test_a_limit_is_an_amount(chooser: AI, dollars: float) -> None:
    with pytest.raises(ValueError, match="amount"):
        chooser.set_limit(dollars)
