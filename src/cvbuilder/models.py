"""The AI models you can choose from, and what they cost."""

from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

MAX_TOKENS = 16_000
TIMEOUT = 180.0  # seconds; a long thesis can take a while
HELP = {
    400: "the request was refused; check that your account has credit",
    401: "the API key was not accepted",
    403: "the API key may not use this model",
    404: "this model does not exist (any more); choose another one in Settings",
    429: "you reached your limit, or there is no credit left",
}


class AIError(ValueError):
    """The AI could not answer, with a reason that is useful to the user."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


def refused(service: str, status: int) -> AIError:
    """The error for an answer with this HTTP status."""
    reason = HELP.get(status, "the service has a problem, try again later")
    return AIError(f"{service}: {reason} (error {status})", status)


@dataclass(frozen=True)
class Usage:
    """How many tokens one question used. A token is about three quarters of a word."""

    new: int = 0  # text that was read at the normal price
    out: int = 0  # the answer, and the thinking before it
    saved: int = 0  # text that was read and kept for the next question
    reused: int = 0  # text that was kept from an earlier question


@dataclass(frozen=True)
class Model:
    """One model. The prices are in dollars per million tokens, as of December 2026."""

    provider: str
    id: str
    label: str
    new: float
    out: float
    saved: float
    reused: float
    effort: str = "low"  # strong models write well with little thinking, which saves money
    long: int | None = None  # from this many tokens, the price is `long_factor` times as high
    long_factor: float = 1

    @property
    def key(self) -> str:
        """The name in the settings."""
        return f"{self.provider}/{self.id}"

    def dollars(self, usage: Usage) -> float:
        """What one question cost."""
        total = (
            usage.new * self.new
            + usage.out * self.out
            + usage.saved * self.saved
            + usage.reused * self.reused
        ) / 1_000_000
        is_long = self.long and usage.new + usage.saved + usage.reused > self.long
        return total * self.long_factor if is_long else total

    @property
    def cents(self) -> float:
        """Roughly what a normal question costs, in cents."""
        return 100 * self.dollars(Usage(saved=6_000, out=800))


@dataclass(frozen=True)
class Provider:
    """A company, or another way, to reach models."""

    id: str
    name: str
    writer: str  # the models that are used until you choose others
    filer: str
    key_name: str = ""
    key_start: str = ""
    key_page: str = ""


PLAN = "plan"
PROVIDERS = {
    provider.id: provider
    for provider in (
        Provider(
            *("claude", "Claude", "claude-opus-5-6", "claude-haiku-5-5"),
            *("ANTHROPIC_API_KEY", "sk-ant-", "https://platform.claude.com/keys/api-keys"),
        ),
        Provider(PLAN, "Claude, on your Claude plan", "claude-opus-5-6", "claude-haiku-5-5"),
        Provider(
            *("openai", "ChatGPT", "gpt-6.2-sol", "gpt-6-luna"),
            *("OPENAI_API_KEY", "sk-", "https://platform.openai.com/api-keys"),
        ),
        Provider(
            *("google", "Gemini", "gemini-helium", "gemini-3.5-flash-lite"),
            *("GEMINI_API_KEY", "", "https://aistudio.google.com/apikey"),
        ),
    )
}

_CLAUDE = [
    ("claude-opus-5-6", "Claude Opus 5.6", 4, 20, 5, 0.20),
    ("claude-sonnet-5-6", "Claude Sonnet 5.6", 2, 10, 2.50, 0.10),
    ("claude-haiku-5-5", "Claude Haiku 5.5", 0.10, 0.50, 0.125, 0.01, "medium", 100_000, 5),
]
MODELS = {
    model.key: model
    for model in (
        *(Model("claude", *row) for row in _CLAUDE),
        *(Model(PLAN, *row) for row in _CLAUDE),
        Model("openai", "gpt-6.3-astra", "GPT-6.3 Astra", 8, 40, 10, 0.40, "low", 272_000, 2),
        Model("openai", "gpt-6.2-sol", "GPT-6.2 Sol", 2, 10, 2.50, 0.10, "low", 272_000, 2),
        Model("openai", "gpt-6-luna", "GPT-6 Luna", 0.10, 0.50, 0.125, 0.01, "medium", 272_000, 2),
        Model("google", "gemini-4-carbon", "Gemini 4 Carbon", 4, 20, 4, 0.20),
        Model("google", "gemini-helium", "Gemini Helium", 1.50, 7.50, 1.50, 0.075),
        Model(
            *("google", "gemini-3.5-flash-lite", "Gemini 3.5 Flash-Lite"),
            *(0.30, 2.50, 0.30, 0.03, "medium"),
        ),
    )
}


def closed_schema(answer: type[BaseModel]) -> dict[str, Any]:
    """The format of an answer, where nothing may be added. OpenAI asks for this."""

    def close(part: Any) -> Any:
        if isinstance(part, list):
            return [close(item) for item in part]
        if not isinstance(part, dict):
            return part
        closed = {name: close(value) for name, value in part.items()}
        return closed | {"additionalProperties": False} if part.get("type") == "object" else closed

    return close(answer.model_json_schema())
