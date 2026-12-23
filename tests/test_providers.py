"""The real requests of every provider, sent to a small fake server on this computer."""

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import pytest

from cvbuilder import others
from cvbuilder.ai import ASK, CHECK
from cvbuilder.assistant import Filing, Question
from cvbuilder.models import MODELS, AIError, Usage, closed_schema

ANSWER = {"question": "How many?", "why": "Scale"}
TEXT = json.dumps(ANSWER)
USED = Usage(new=1000, out=2000, reused=5000)
CLAUDE = {
    "id": "msg_1",
    "type": "message",
    "role": "assistant",
    "model": "claude-opus-5-6",
    "content": [{"type": "text", "text": TEXT}],
    "stop_reason": "end_turn",
    "stop_sequence": None,
    "usage": {"input_tokens": 1000, "output_tokens": 2000, "cache_read_input_tokens": 5000},
}
OPENAI = {
    "status": "completed",
    "output": [
        {"type": "reasoning", "summary": []},
        {"type": "message", "content": [{"type": "output_text", "text": TEXT}]},
    ],
    "usage": {
        "input_tokens": 6000,
        "output_tokens": 2000,
        "input_tokens_details": {"cached_tokens": 5000},
    },
}
GOOGLE = {
    "status": "completed",
    "steps": [
        {"type": "thought"},
        {"type": "model_output", "content": [{"type": "text", "text": TEXT}]},
    ],
    "usage": {
        "total_input_tokens": 6000,
        "total_output_tokens": 500,
        "total_thought_tokens": 1500,
        "total_cached_tokens": 5000,
    },
}
CASES = [
    ("claude/claude-opus-5-6", CLAUDE),
    ("openai/gpt-6.2-sol", OPENAI),
    ("google/gemini-helium", GOOGLE),
]


class Server(HTTPServer):
    status = 200
    answer: dict[str, Any]
    body: dict[str, Any]
    seen: dict[str, str]


class Handler(BaseHTTPRequestHandler):
    server: Server

    def do_GET(self) -> None:
        self.server.seen = {name.lower(): value for name, value in self.headers.items()}
        body = json.dumps(self.server.answer).encode()
        self.send_response(self.server.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        self.server.body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.do_GET()

    def log_message(self, format: str, *args: object) -> None:
        """Keep the test output clean."""


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Iterator[Server]:
    running = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=running.serve_forever, args=(0.01,), daemon=True).start()
    address = f"http://127.0.0.1:{running.server_port}"
    monkeypatch.setenv("ANTHROPIC_BASE_URL", address)
    monkeypatch.setattr(others, "OPENAI", address)
    monkeypatch.setattr(others, "GOOGLE", address)
    yield running
    running.shutdown()
    running.server_close()


def ask(key: str, used: list[Usage]) -> Question:
    model = MODELS[key]
    return ASK[model.provider]("my-key", model, "background", "task", Question, used.append)


@pytest.mark.parametrize(("model", "answer"), CASES)
def test_every_provider_answers_and_its_use_is_counted(
    server: Server, model: str, answer: dict[str, Any]
) -> None:
    server.answer = answer
    used: list[Usage] = []
    assert ask(model, used) == Question(**ANSWER)
    assert used == [USED]
    assert server.body["model"] == model.partition("/")[2]
    assert "background" in json.dumps(server.body) and "task" in json.dumps(server.body)
    assert "my-key" not in json.dumps(server.body)
    assert "my-key" in json.dumps(server.seen)


def test_other_companies_are_asked_not_to_keep_the_text(server: Server) -> None:
    for model, answer in CASES[1:]:
        server.answer = answer
        ask(model, [])
        assert server.body["store"] is False


@pytest.mark.parametrize(("model", "answer"), CASES)
def test_a_wrong_key_is_explained(server: Server, model: str, answer: dict[str, Any]) -> None:
    server.status, server.answer = 401, {}
    with pytest.raises(AIError, match="key was not accepted"):
        ask(model, [])
    with pytest.raises(AIError, match="key was not accepted"):
        CHECK[MODELS[model].provider]("my-key")


@pytest.mark.parametrize(("model", "answer"), CASES)
def test_an_answer_that_was_stopped_is_paid_but_not_used(
    server: Server, model: str, answer: dict[str, Any]
) -> None:
    server.answer = answer | {"stop_reason": "refusal", "status": "incomplete"}
    used: list[Usage] = []
    with pytest.raises(AIError, match="no complete answer"):
        ask(model, used)
    assert used == [USED]


def test_openai_gets_a_format_where_everything_is_required() -> None:
    schema = closed_schema(Filing)
    for part in (schema, *schema["$defs"].values()):
        assert part["additionalProperties"] is False
        assert part["required"] == list(part["properties"])


def test_prices() -> None:
    opus, haiku = MODELS["claude/claude-opus-5-6"], MODELS["claude/claude-haiku-5-5"]
    assert opus.dollars(USED) == pytest.approx(0.045)  # 1000 x $4 + 2000 x $20 + 5000 x $0.20
    assert haiku.dollars(USED) == pytest.approx(0.00115)
    assert haiku.dollars(Usage(new=200_000)) == pytest.approx(0.10)  # long texts cost more
