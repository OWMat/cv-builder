"""A local page for improving a CV: pick or type a wording and see the result right away.

The alternatives and notes per line live in `<cv>.options.json`, next to the CV. They are matched on
the text of the line, so the CV itself stays plain Markdown. Asking for new alternatives creates
`<cv>.request`; whoever writes them removes that file, and the page then shows the result.
"""

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from cvbuilder.build import build

PAGE = Path(__file__).parents[2] / "templates" / "editor.html"
LINE = re.compile(r"(?P<mark>#{1,4} |- )?(?P<text>.*)")
KINDS = {"# ": "name", "## ": "section", "### ": "entry", "#### ": "role", "- ": "bullet"}


def split_line(raw: str) -> tuple[str, str]:
    """Split a Markdown line into its mark ("- ", "## ") and its text."""
    match = LINE.fullmatch(raw.strip())
    return match["mark"] or "", match["text"].strip()


def replace_line(markdown: str, number: int, old: str, new: str) -> str:
    """Replace the text of one line, or remove the line when the new text is empty."""
    lines = markdown.splitlines()
    if not 0 <= number < len(lines) or split_line(lines[number])[1] != old:
        raise ValueError("this line was changed somewhere else, so the page was refreshed")
    new = " ".join(new.split())
    lines[number : number + 1] = [split_line(lines[number])[0] + new] if new else []
    return "\n".join(lines) + "\n"


class Editor:
    """One CV that is being edited, with its alternatives and an undo history."""

    def __init__(self, cv_path: Path) -> None:
        self.cv_path = cv_path
        self.options_path = cv_path.with_suffix(".options.json")
        self.request_path = cv_path.with_suffix(".request")
        self.history: list[tuple[str, str, str, str]] = []  # CV before and after, old and new text
        self.problems: list[str] = []
        self.rebuild()

    def _load(self) -> tuple[str, list[dict[str, Any]]]:
        saved = self.options_path
        options = json.loads(saved.read_text(encoding="utf-8")) if saved.exists() else []
        return self.cv_path.read_text(encoding="utf-8"), options

    def _save(self, markdown: str, options: list[dict[str, Any]]) -> None:
        self.cv_path.write_text(markdown, encoding="utf-8", newline="\n")
        text = json.dumps(options, ensure_ascii=False, indent=2)
        self.options_path.write_text(text + "\n", encoding="utf-8", newline="\n")

    @staticmethod
    def _entry(options: list[dict[str, Any]], text: str) -> dict[str, Any]:
        """The alternatives for a line; a new, empty entry when there are none yet."""
        for entry in options:
            if entry["line"] == text:
                return entry
        options.append({"line": text, "options": [], "note": ""})
        return options[-1]

    def rebuild(self) -> None:
        """Build the CV. When that fails, the last good page stays and the reason is shown."""
        try:
            _, unknown = build(self.cv_path)
            self.problems = [f"Not in your facts: {line}" for line in unknown]
        except (FileNotFoundError, ValueError) as error:
            self.problems = [str(error)]

    def state(self) -> dict[str, Any]:
        """Everything the page needs."""
        markdown, options = self._load()
        lines = []
        for number, raw in enumerate(markdown.splitlines()):
            mark, text = split_line(raw)
            if text:
                entry = self._entry(options, text)
                lines.append(
                    {
                        "number": number,
                        "kind": KINDS.get(mark, "text"),
                        "text": text,
                        "options": entry["options"],
                        "note": entry["note"],
                    }
                )
        return {
            "lines": lines,
            "problems": self.problems,
            "canUndo": bool(self.history),
            "waiting": self.request_path.exists(),
        }

    def change(self, number: int, old: str, new: str) -> None:
        """Use another wording. The old one stays available as an alternative."""
        markdown, options = self._load()
        changed = replace_line(markdown, number, old, new)
        text = " ".join(new.split())
        self.history.append((markdown, changed, old, text))
        if text:
            entry = self._entry(options, old)
            entry["options"] = list(dict.fromkeys([*entry["options"], old, text]))
            entry["line"] = text
        self._save(changed, options)
        self.rebuild()

    def note(self, line: str, note: str) -> None:
        """Save what is wrong with a line, as input for new alternatives."""
        markdown, options = self._load()
        self._entry(options, line)["note"] = note.strip()
        self._save(markdown, options)

    def ask(self) -> None:
        """Ask for new alternatives for the lines with a note."""
        if not any(line["note"] for line in self.state()["lines"]):
            raise ValueError("first write under a line what is off about it")
        self.request_path.touch()

    def undo(self) -> None:
        """Take back the last change. Notes and alternatives stay."""
        if not self.history:
            return
        before, after, old, new = self.history.pop()
        markdown, options = self._load()
        if markdown != after:
            self.history.clear()
            raise ValueError("the CV was changed somewhere else, so there is nothing to undo")
        if new:
            self._entry(options, new)["line"] = old
        self._save(before, options)
        self.rebuild()


class Server(ThreadingHTTPServer):
    """Serves one editor, only to this computer."""

    allow_reuse_address = False  # on Windows, two servers could otherwise share one port

    def __init__(self, editor: Editor, port: int) -> None:
        super().__init__(("127.0.0.1", port), Handler)
        self.editor = editor
        self.lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    server: Server

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_state(self, error: str | None = None) -> None:
        state = self.server.editor.state() | {"error": error}
        self._send(200, "application/json", json.dumps(state).encode())

    def _is_local(self) -> bool:
        """Other websites must not be able to read or change the CV through the browser."""
        port = self.server.server_address[1]
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self) -> None:
        if not self._is_local():
            return self._send(403, "text/plain", b"local use only")
        path = self.path.partition("?")[0]
        with self.server.lock:
            if path == "/":
                self._send(200, "text/html; charset=utf-8", PAGE.read_bytes())
            elif path == "/state":
                self._send_state()
            elif path == "/page.png" and (image := self._image()).exists():
                self._send(200, "image/png", image.read_bytes())
            else:
                self._send(404, "text/plain", b"not found")

    def _image(self) -> Path:
        return self.server.editor.cv_path.with_suffix(".png")

    def do_POST(self) -> None:
        # A browser only sends JSON to another site after asking first, and that is never allowed.
        if not self._is_local() or self.headers.get("Content-Type") != "application/json":
            return self._send(403, "text/plain", b"local use only")
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        editor, error = self.server.editor, None
        with self.server.lock:
            try:
                if self.path == "/change":
                    editor.change(data["number"], data["old"], data["new"])
                elif self.path == "/note":
                    editor.note(data["line"], data["note"])
                elif self.path == "/ask":
                    editor.ask()
                elif self.path == "/undo":
                    editor.undo()
                else:
                    return self._send(404, "text/plain", b"not found")
            except ValueError as problem:
                error = str(problem)
            self._send_state(error)

    def log_message(self, format: str, *args: object) -> None:
        """Keep the terminal quiet."""
