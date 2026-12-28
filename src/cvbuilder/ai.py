"""The AI: which model does which job, with which key, within the monthly limit."""

import math
from typing import Any

from pydantic import BaseModel

from cvbuilder import claude, claude_code, others
from cvbuilder.costs import Costs
from cvbuilder.models import MODELS, PLAN, PROVIDERS, AIError, Model
from cvbuilder.settings import save_setting, setting

ASK = {
    "claude": claude.ask,
    PLAN: claude_code.ask,
    "openai": others.ask_openai,
    "google": others.ask_google,
}
CHECK = {"claude": claude.check, "openai": others.check_openai, "google": others.check_google}
JOBS = {
    "write": (
        "WRITING_MODEL",
        "Writes",
        "New wording for your CV, cover letters and translations.",
    ),
    "review": (
        "REVIEWING_MODEL",
        "Reviews",
        "Reads your whole CV, compares it with a vacancy, and prepares you for the interview.",
    ),
    "file": (
        "FILING_MODEL",
        "Sorts",
        "Sorts your notes, reads an old CV and asks you questions. Easy work.",
    ),
    "check": (
        "CHECKING_MODEL",
        "Checks",
        "Looks for claims in new lines that your cards do not support. Easy work.",
    ),
}
EASY = ("file", "check")  # jobs that a small and cheap model does well


class AI:
    """Sends every question to the model that was chosen for that job."""

    def __init__(self, costs: Costs) -> None:
        self.costs = costs

    @property
    def limit(self) -> float:
        """The AI stops for the month when it has cost this many dollars."""
        try:
            return float(setting("MONTHLY_LIMIT", "10"))
        except ValueError:
            return 10.0

    def is_available(self, provider: str) -> bool:
        """Whether there is a key for a provider, or Claude Code for the plan."""
        if provider == PLAN:
            return claude_code.is_installed()
        return bool(setting(PROVIDERS[provider].key_name))

    def model(self, job: str) -> Model | None:
        """The chosen model for a job, or a good one that is available."""
        chosen = MODELS.get(setting(JOBS[job][0]))
        if chosen and self.is_available(chosen.provider):
            return chosen
        for provider in PROVIDERS.values():
            if self.is_available(provider.id):
                name = provider.filer if job in EASY else provider.writer
                return MODELS[f"{provider.id}/{name}"]
        return None

    def ready(self, job: str) -> Model:
        """The model for a job, or an error that says why the AI can't do it now."""
        model = self.model(job)
        if model is None:
            raise AIError("add an API key in Settings to use the AI")
        if model.provider != PLAN and self.costs.this_month()["dollars"] >= self.limit:
            raise AIError(f"the AI reached your limit of ${self.limit:g} for this month")
        return model

    def ask[T: BaseModel](self, background: str, task: str, answer: type[T], job: str) -> T:
        """Give the model for this job a task, and get an answer in the given format."""
        model = self.ready(job)
        if model.provider == PLAN:
            return self._send(model, "", background, task, answer, lambda usage: None)
        key = setting(PROVIDERS[model.provider].key_name)

        def used(usage: Any) -> None:
            self.costs.add(model.dollars(usage))

        return self._send(model, key, background, task, answer, used)

    def _send(self, model: Model, *question: Any) -> Any:
        key, *rest = question
        return ASK[model.provider](key, model, *rest)

    # --- The settings page --------------------------------------------------------------------

    @property
    def payment(self) -> str:
        """Who pays: an API "key", the Claude "plan", or nobody when the AI is off."""
        models = [self.model(job) for job in JOBS]
        if None in models:
            return ""
        return "plan" if all(model.provider == PLAN for model in models) else "key"

    def settings(self) -> dict[str, Any]:
        """Everything the settings page shows. Keys never leave this computer's `.env` file."""
        providers = [
            {
                "id": provider.id,
                "name": provider.name,
                "available": self.is_available(provider.id),
                "keyPage": provider.key_page,
                "models": [
                    {"key": model.key, "label": model.label, "cents": model.cents}
                    for model in MODELS.values()
                    if model.provider == provider.id
                ],
            }
            for provider in PROVIDERS.values()
        ]
        jobs = []
        for job, (_, title, text) in JOBS.items():
            model = self.model(job)
            jobs.append({"id": job, "title": title, "text": text, "model": model and model.key})
        return {"providers": providers, "jobs": jobs, "limit": self.limit}

    def save_key(self, provider: str, key: str) -> None:
        """Save a key after checking that it works, or remove it when it is empty."""
        found = PROVIDERS.get(provider)
        if found is None or not found.key_name:
            raise ValueError("this provider has no key")
        key = key.strip()
        if key:
            is_claude = key.startswith(PROVIDERS["claude"].key_start)
            if not key.startswith(found.key_start) or is_claude != (provider == "claude"):
                raise ValueError(f"this does not look like a key for {found.name}")
            if not key.isascii() or any(not c.isprintable() or c.isspace() for c in key):
                raise ValueError("a key has no spaces; copy it again")
            self._check_key(provider, key)
        save_setting(found.key_name, key)

    @staticmethod
    def _check_key(provider: str, key: str) -> None:
        try:
            CHECK[provider](key)
        except AIError as error:
            if error.status == 403:  # a key can be allowed to ask, but not to list the models
                return
            if error.status in (400, 401):
                name = PROVIDERS[provider].name
                message = f"{name} did not accept this key. A new key can take a minute to work."
                raise AIError(message) from error
            raise

    def choose(self, job: str, model: str) -> None:
        """Let another model do a job."""
        if job not in JOBS or model not in MODELS:
            raise ValueError("this model does not exist")
        if not self.is_available(MODELS[model].provider):
            raise ValueError("add a key for this model first")
        save_setting(JOBS[job][0], model)

    def set_limit(self, dollars: float) -> None:
        """Change the monthly limit."""
        if not math.isfinite(dollars) or dollars < 0:
            raise ValueError("the limit is an amount in dollars")
        save_setting("MONTHLY_LIMIT", f"{dollars:g}")
