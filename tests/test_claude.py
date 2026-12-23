"""The real SDK, talking to a small fake server on this computer."""

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from cvbuilder.assistant import Question
from cvbuilder.claude import AIError, Claude

ANSWER = {"question": "How many?", "why": "Scale"}
USAGE = {"input_tokens": 1000, "output_tokens": 2000, "cache_read_input_tokens": 5000}


class Server(HTTPServer):
    status = 200
    stop_reason = "end_turn"
    received: dict


class Handler(BaseHTTPRequestHandler):
    server: Server

    def do_POST(self) -> None:
        length = int(self.headers["Content-Length"])
        self.server.received = json.loads(self.rfile.read(length))
        message = {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "claude-haiku-5-5",
            "content": [{"type": "text", "text": json.dumps(ANSWER)}],
            "stop_reason": self.server.stop_reason,
            "stop_sequence": None,
            "usage": USAGE,
        }
        body = json.dumps(message).encode()
        self.send_response(self.server.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Keep the test output clean."""


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Iterator[Server]:
    running = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=running.serve_forever, daemon=True).start()
    monkeypatch.setenv("ANTHROPIC_BASE_URL", f"http://127.0.0.1:{running.server_port}")
    monkeypatch.setenv("WRITING_MODEL", "")
    monkeypatch.setenv("FILING_MODEL", "")
    yield running
    running.shutdown()
    running.server_close()


def test_opus_writes(server: Server) -> None:
    costs: list[float] = []
    Claude("key", costs.append).ask("background", "task", Question, writing=True)
    assert server.received["model"] == "claude-opus-5-6"
    assert costs == [pytest.approx(0.045)]  # 1000 x $4 + 2000 x $20 + 5000 x $0.20, per million


def test_the_cheapest_model_files_and_the_cost_is_counted(server: Server) -> None:
    costs: list[float] = []
    answer = Claude("key", costs.append).ask("background", "task", Question, writing=False)
    assert answer == Question(**ANSWER)
    assert server.received["model"] == "claude-haiku-5-5"
    assert server.received["system"][0]["cache_control"] == {"type": "ephemeral"}
    # 1000 x $0.10 + 2000 x $0.50 + 5000 x $0.01, per million
    assert costs == [pytest.approx(0.00115)]


def test_a_wrong_key_is_explained(server: Server) -> None:
    server.status = 401
    with pytest.raises(AIError, match="key was not accepted"):
        Claude("key").ask("background", "task", Question, writing=False)


def test_an_answer_that_was_stopped_is_not_used(server: Server) -> None:
    server.stop_reason = "refusal"
    with pytest.raises(AIError, match="no complete answer"):
        Claude("key").ask("background", "task", Question, writing=False)
