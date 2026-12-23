"""Asks ChatGPT and Gemini, with an API key. Two small requests, so no extra packages."""

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, ValidationError

from cvbuilder.models import MAX_TOKENS, TIMEOUT, AIError, Model, Usage, closed_schema, refused

OPENAI = "https://api.openai.com/v1"
GOOGLE = "https://generativelanguage.googleapis.com/v1beta"


def ask_openai[T: BaseModel](
    key: str,
    model: Model,
    background: str,
    task: str,
    answer: type[T],
    used: Callable[[Usage], None],
) -> T:
    """Give a GPT model a task. The background comes first, so OpenAI can reuse it."""
    schema = {"name": answer.__name__, "strict": True, "schema": closed_schema(answer)}
    body = {
        "model": model.id,
        "input": [
            {"role": "developer", "content": background},
            {"role": "user", "content": task},
        ],
        "text": {"format": {"type": "json_schema", **schema}},
        "reasoning": {"effort": model.effort},
        "max_output_tokens": MAX_TOKENS,
        "store": False,
    }
    response = _call("ChatGPT", f"{OPENAI}/responses", _openai_key(key), body)
    usage = response.get("usage") or {}
    details = usage.get("input_tokens_details") or {}
    reused = details.get("cached_tokens") or 0
    saved = details.get("cache_write_tokens") or usage.get("cache_write_tokens") or 0
    new = max(0, usage.get("input_tokens", 0) - reused - saved)
    used(Usage(new, usage.get("output_tokens", 0), saved, reused))
    text = _text(response.get("output"), "message", "output_text")
    return _read("ChatGPT", response, text, answer)


def ask_google[T: BaseModel](
    key: str,
    model: Model,
    background: str,
    task: str,
    answer: type[T],
    used: Callable[[Usage], None],
) -> T:
    """Give a Gemini model a task."""
    schema = {"mime_type": "application/json", "schema": closed_schema(answer)}
    body = {
        "model": model.id,
        "system_instruction": background,
        "input": task,
        "response_format": {"type": "text", **schema},
        "generation_config": {"thinking_level": model.effort, "max_output_tokens": MAX_TOKENS},
        "store": False,
    }
    response = _call("Gemini", f"{GOOGLE}/interactions", _google_key(key), body)
    usage = response.get("usage") or {}
    reused = usage.get("total_cached_tokens") or 0
    out = (usage.get("total_output_tokens") or 0) + (usage.get("total_thought_tokens") or 0)
    used(Usage(max(0, (usage.get("total_input_tokens") or 0) - reused), out, 0, reused))
    text = _text(response.get("steps"), "model_output", "text")
    return _read("Gemini", response, text, answer)


def check_openai(key: str) -> None:
    """Ask for the list of models, which is free, to see whether a key works."""
    _call("ChatGPT", f"{OPENAI}/models", _openai_key(key), timeout=20)


def check_google(key: str) -> None:
    """Ask for the list of models, which is free, to see whether a key works."""
    _call("Gemini", f"{GOOGLE}/models?pageSize=1", _google_key(key), timeout=20)


def _openai_key(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def _google_key(key: str) -> dict[str, str]:
    return {"x-goog-api-key": key, "Api-Revision": "2026-05-20"}


def _call(
    service: str,
    url: str,
    headers: dict[str, str],
    body: dict[str, Any] | None = None,
    timeout: float = TIMEOUT,
) -> dict[str, Any]:
    """Send a request and read the JSON that comes back."""
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        url, data, headers | {"Content-Type": "application/json", "User-Agent": "cv-builder"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise refused(service, error.code) from error
    except (OSError, ValueError) as error:
        raise AIError(f"{service} can't be reached. Check your connection.") from error


def _text(parts: list[dict[str, Any]] | None, part_type: str, text_type: str) -> str:
    """The text of an answer; thinking and other parts are skipped."""
    return "".join(
        content.get("text", "")
        for part in parts or []
        if part.get("type") == part_type
        for content in part.get("content") or []
        if content.get("type") == text_type
    )


def _read[T: BaseModel](service: str, response: dict[str, Any], text: str, answer: type[T]) -> T:
    if response.get("status") != "completed" or not text:
        raise AIError(f"{service} gave no complete answer ({response.get('status')})")
    try:
        return answer.model_validate_json(text)
    except ValidationError as error:
        raise AIError(f"{service} gave no complete answer, try again") from error
