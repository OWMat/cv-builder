"""Claude Code itself is replaced by a function that remembers what it was given."""

import json
import subprocess
from typing import Any

import pytest

from cvbuilder.assistant import Question
from cvbuilder.claude import AIError
from cvbuilder.claude_code import ClaudeCode

ANSWER = {"question": "How many?", "why": "Scale"}


def answer_with(monkeypatch: pytest.MonkeyPatch, output: str) -> dict[str, Any]:
    """Let Claude Code give this output, and return what it was started with."""
    seen: dict[str, Any] = {}

    def run(command: list[str], **options: Any) -> subprocess.CompletedProcess:
        seen.update(options, command=command)
        return subprocess.CompletedProcess(command, 0, stdout=output)

    monkeypatch.setattr("shutil.which", lambda name: "claude")
    monkeypatch.setattr("subprocess.run", run)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret")
    return seen


def test_personal_text_and_the_key_stay_out_of_the_command(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = answer_with(monkeypatch, json.dumps({"structured_output": ANSWER}))
    answer = ClaudeCode().ask("my career", "my note", Question, writing=False)
    assert answer == Question(**ANSWER)
    assert "my career" in seen["input"] and "my note" in seen["input"]
    assert not any("my career" in part or "my note" in part for part in seen["command"])
    assert "ANTHROPIC_API_KEY" not in seen["env"]


@pytest.mark.parametrize(
    ("output", "reason"),
    [
        ("", "gave no answer"),
        ('{"is_error": true, "result": "Not logged in"}', "Not logged in"),
        ('{"result": "Hello"}', "no complete answer"),
    ],
)
def test_problems_are_explained(monkeypatch: pytest.MonkeyPatch, output: str, reason: str) -> None:
    answer_with(monkeypatch, output)
    with pytest.raises(AIError, match=reason):
        ClaudeCode().ask("background", "task", Question, writing=True)


def test_it_says_when_claude_code_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shutil.which", lambda name: None)
    with pytest.raises(AIError, match="not installed"):
        ClaudeCode()
