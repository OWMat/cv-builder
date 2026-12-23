"""Claude through Claude Code, for someone who has that and no API key.

Questions count towards the limits of their own Claude plan, so the studio counts no costs. It is
slower than the API.
"""

import json
import os
import shutil
import subprocess
import tempfile

from pydantic import BaseModel, ValidationError

from cvbuilder.claude import TIMEOUT, AIError, Claude

# Without this, Windows shows a terminal for every question when the studio itself has none.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class ClaudeCode(Claude):
    """Asks one question per run, without tools, settings or a saved conversation."""

    payment = "plan"

    def __init__(self) -> None:
        super().__init__("")
        program = shutil.which("claude")
        if program is None:
            raise AIError("Claude Code is not installed on this computer")
        self.program = program

    def ask[T: BaseModel](self, background: str, task: str, answer: type[T], writing: bool) -> T:
        """Give Claude a task, and get an answer in the given format."""
        command = [
            self.program,
            "--print",
            *("--model", self.writing_model if writing else self.filing_model),
            *("--effort", "low" if writing else "medium"),
            *("--system-prompt", "Do the task in the message."),
            *("--tools", ""),
            *("--setting-sources", ""),
            "--strict-mcp-config",
            "--no-session-persistence",
            *("--output-format", "json"),
            *("--json-schema", json.dumps(answer.model_json_schema())),
        ]
        # With a key in the environment, Claude Code would use that instead of the plan.
        environment = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        try:
            done = subprocess.run(
                command,
                input=f"{background}\n\n{task}",  # not in the command, which others could see
                capture_output=True,
                encoding="utf-8",
                env=environment,
                cwd=tempfile.gettempdir(),  # away from the instructions of a project
                timeout=TIMEOUT,
                creationflags=NO_WINDOW,
            )
            result = json.loads(done.stdout)
        except subprocess.TimeoutExpired as error:
            raise AIError("Claude Code took too long, try again") from error
        except ValueError as error:
            raise AIError("Claude Code gave no answer. Does `claude` work by itself?") from error
        if result.get("is_error"):
            raise AIError(f"Claude Code: {result.get('result') or 'something went wrong'}")
        try:
            return answer.model_validate(result.get("structured_output"))
        except ValidationError as error:
            raise AIError("Claude gave no complete answer, try again") from error
