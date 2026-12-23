"""Claude, the AI model that helps, and what it costs.

Writing gets the strongest wording from Opus, for 1 to 5 cents per question. Filing notes is easier
work, so Haiku does that for about a tenth of a cent. Both can be changed in `.env`.
"""

import json
from collections.abc import Callable
from datetime import date
from pathlib import Path

import anthropic
from pydantic import BaseModel

from cvbuilder.settings import setting

WRITING_MODEL = "claude-opus-5-6"
FILING_MODEL = "claude-haiku-5-5"
MAX_TOKENS = 16_000
TIMEOUT = 180.0  # seconds; a long thesis can take a while
HELP = {
    400: "the request was refused; check that your account has credit",
    401: "the API key was not accepted",
    403: "the API key may not use this model",
    404: "this model does not exist; check the models in .env",
    429: "you reached your limit, try again later",
}
# Dollars per million tokens: input, output, saving text for reuse, reusing saved text.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
    "claude-sonnet-5-6": (2.00, 10.00, 2.50, 0.10),
    "claude-opus-5-6": (4.00, 20.00, 5.00, 0.20),
}


class AIError(ValueError):
    """Claude could not answer, with a reason that is useful to the user."""


class Claude:
    """Claude, with a function that is told what every question cost."""

    payment = "key"  # who pays: an API key, or the "plan" of a Claude Code login

    def __init__(self, key: str, on_cost: Callable[[float], None] = lambda dollars: None) -> None:
        self.key = key
        self.on_cost = on_cost
        self.writing_model = setting("WRITING_MODEL", WRITING_MODEL)
        self.filing_model = setting("FILING_MODEL", FILING_MODEL)

    def ask[T: BaseModel](self, background: str, task: str, answer: type[T], writing: bool) -> T:
        """Give Claude a task, and get an answer in the given format.

        The background comes first and stays the same between questions, so Claude can reuse it for
        five minutes ("prompt caching"). Reused text costs a tenth or less of the normal price.
        """
        model = self.writing_model if writing else self.filing_model
        client = anthropic.Anthropic(api_key=self.key, timeout=TIMEOUT)
        try:
            response = client.messages.parse(
                model=model,
                max_tokens=MAX_TOKENS,
                system=[
                    {"type": "text", "text": background, "cache_control": {"type": "ephemeral"}}
                ],
                messages=[{"role": "user", "content": task}],
                output_format=answer,
                # Opus is strong enough to write well with little thinking, which saves money.
                output_config={"effort": "low" if writing else "medium"},
            )
        except anthropic.APIStatusError as error:
            reason = HELP.get(error.status_code, "the service has a problem, try again later")
            raise AIError(f"Claude: {reason} (error {error.status_code})") from error
        except anthropic.APIConnectionError as error:
            raise AIError("Claude can't be reached. Check your connection.") from error
        except ValueError as error:  # the answer was cut off, so it is not valid JSON
            raise AIError("Claude gave no complete answer, try again") from error
        self.on_cost(dollars(model, response.usage))
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            raise AIError(f"Claude gave no complete answer ({response.stop_reason})")
        return response.parsed_output


def dollars(model: str, usage: anthropic.types.Usage) -> float:
    """What one question cost. A model without a known price counts as free."""
    tokens = (
        usage.input_tokens,
        usage.output_tokens,
        usage.cache_creation_input_tokens or 0,
        usage.cache_read_input_tokens or 0,
    )
    prices = PRICES.get(model, (0, 0, 0, 0))
    total = sum(count * price for count, price in zip(tokens, prices, strict=True)) / 1_000_000
    is_long = usage.input_tokens + tokens[2] + tokens[3] > 100_000
    return total * 5 if is_long and model == FILING_MODEL else total  # long texts cost more


class Costs:
    """What the AI cost per month, in a small file."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _load(self) -> dict[str, dict[str, float]]:
        return json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def add(self, amount: float) -> None:
        """Count one question."""
        months = self._load()
        total = months.setdefault(f"{date.today():%Y-%m}", {"questions": 0, "dollars": 0.0})
        total["questions"] += 1
        total["dollars"] += amount
        self.path.write_text(json.dumps(months, indent=2) + "\n", encoding="utf-8", newline="\n")

    def this_month(self) -> dict[str, float]:
        """The total of this month."""
        return self._load().get(f"{date.today():%Y-%m}", {"questions": 0, "dollars": 0.0})
