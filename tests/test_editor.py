import http.client
import json
import shutil
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from cvbuilder.editor import Editor, Server, replace_line

DATA = Path(__file__).parent / "data"
BULLET = "Forecasts water levels at 12 stations, tested on 2,000 days"


@pytest.fixture
def editor(tmp_path: Path) -> Editor:
    shutil.copy(DATA / "facts.md", tmp_path)
    return Editor(Path(shutil.copy(DATA / "cv.md", tmp_path)))


@pytest.fixture
def server(editor: Editor) -> Iterator[Server]:
    running = Server(editor, 0)
    threading.Thread(target=running.serve_forever, daemon=True).start()
    yield running
    running.shutdown()
    running.server_close()


def find(editor: Editor, text: str) -> dict:
    return next(line for line in editor.state()["lines"] if line["text"] == text)


def test_replace_line_keeps_the_mark_and_the_other_lines() -> None:
    assert replace_line("## Work\n- one\n- two\n", 1, "one", "new\n text") == (
        "## Work\n- new text\n- two\n"
    )
    assert replace_line("- one\n- two\n", 0, "one", "") == "- two\n"


def test_line_that_changed_elsewhere_is_not_overwritten() -> None:
    with pytest.raises(ValueError, match="somewhere else"):
        replace_line("- one\n", 0, "old", "new")


def test_change_keeps_the_old_wording_as_an_option_and_can_be_undone(editor: Editor) -> None:
    before = editor.cv_path.read_text(encoding="utf-8")
    editor.change(find(editor, BULLET)["number"], BULLET, "Forecasts water levels")
    assert find(editor, "Forecasts water levels")["options"] == [BULLET, "Forecasts water levels"]
    editor.undo()
    assert editor.cv_path.read_text(encoding="utf-8") == before


def test_undo_keeps_notes_and_options_that_were_added_later(editor: Editor) -> None:
    editor.change(find(editor, BULLET)["number"], BULLET, "Forecasts tides")
    editor.note("Forecasts tides", "too short")
    editor.undo()
    assert find(editor, BULLET)["note"] == "too short"


def test_undo_does_not_overwrite_a_change_from_somewhere_else(editor: Editor) -> None:
    editor.change(find(editor, BULLET)["number"], BULLET, "Forecasts tides")
    editor.cv_path.write_text("# Someone else\n", encoding="utf-8")
    with pytest.raises(ValueError, match="somewhere else"):
        editor.undo()
    assert editor.cv_path.read_text(encoding="utf-8") == "# Someone else\n"


def test_asking_for_options_needs_a_note(editor: Editor) -> None:
    with pytest.raises(ValueError, match="what is off"):
        editor.ask()
    editor.note(BULLET, "too long")
    editor.ask()
    assert editor.state()["waiting"]
    editor.request_path.unlink()
    assert not editor.state()["waiting"]


def test_unknown_number_and_failed_build_are_reported(editor: Editor) -> None:
    number = find(editor, BULLET)["number"]
    editor.change(number, BULLET, "Runs at 99 stations")
    assert "99 in: Runs at 99 stations" in editor.state()["problems"][0]
    editor.change(number, "Runs at 99 stations", "word " * 3000)
    assert "cut text" in editor.state()["problems"][0]


def test_note_stays_with_its_line(editor: Editor) -> None:
    editor.note(BULLET, " too long ")
    assert find(editor, BULLET)["note"] == "too long"


def test_server_changes_the_cv(server: Server) -> None:
    line = find(server.editor, BULLET)
    connection = http.client.HTTPConnection("127.0.0.1", server.server_address[1])
    body = json.dumps({"number": line["number"], "old": BULLET, "new": "Forecasts tides"})
    connection.request("POST", "/change", body, {"Content-Type": "application/json"})
    state = json.loads(connection.getresponse().read())
    assert any(line["text"] == "Forecasts tides" for line in state["lines"])
    connection.request("GET", "/page.png")
    assert connection.getresponse().read().startswith(b"\x89PNG")


@pytest.mark.parametrize(
    "headers",
    [
        {"Host": "evil.example", "Content-Type": "application/json"},
        {"Content-Type": "text/plain"},
    ],
)
def test_other_websites_cannot_change_the_cv(server: Server, headers: dict[str, str]) -> None:
    connection = http.client.HTTPConnection("127.0.0.1", server.server_address[1])
    connection.request("POST", "/undo", "{}", headers)
    assert connection.getresponse().status == 403
