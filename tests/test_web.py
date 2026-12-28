import socket
import urllib.request
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cvbuilder import serving
from cvbuilder.phone import PhonePage, create_phone_app, phone_key
from cvbuilder.studio import Studio
from cvbuilder.web import create_app
from tests.conftest import BULLET, line

HOST = "http://127.0.0.1:8377"
OURS = {"X-CV-Studio": "1"}


@pytest.fixture
def client(studio: Studio) -> TestClient:
    return TestClient(create_app(studio, 8377), base_url=HOST, headers=OURS)


def test_the_page_and_its_parts_are_served(client: TestClient) -> None:
    assert "CV Builder" in client.get("/").text
    script = client.get("/assets/js/main.js")
    assert script.headers["content-type"].startswith("text/javascript")
    assert client.get("/page/0.png").content.startswith(b"\x89PNG")
    assert client.get("/page/9.png").status_code == 404
    assert client.get("/cv.pdf").content.startswith(b"%PDF")


def test_a_running_app_keeps_its_own_page_after_an_update(
    studio: Studio, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    code = tmp_path / "code"
    (code / "assets" / "js").mkdir(parents=True)
    script, page = code / "assets" / "js" / "main.js", code / "assets" / "studio.html"
    script.write_text("old script", encoding="utf-8")
    page.write_text("old page", encoding="utf-8")
    monkeypatch.setattr(serving, "CODE", code)
    monkeypatch.setattr(serving, "ASSETS", code / "assets")
    client = TestClient(create_app(studio, 8377), base_url=HOST, headers=OURS)
    before = client.get("/api/build").json()["build"]
    assert before == serving.build_id()
    script.write_text("new script", encoding="utf-8")
    page.write_text("new page", encoding="utf-8")
    assert client.get("/assets/js/main.js").text == "old script"
    assert client.get("/").text == "old page"
    assert client.get("/api/build").json()["build"] == before != serving.build_id()


def test_only_the_app_itself_can_stop_the_program(studio: Studio) -> None:
    app, stopped = create_app(studio, 8377), []
    app.state.stop = lambda: stopped.append(True)
    client = TestClient(app, base_url=HOST)
    assert client.post("/api/stop").status_code == 403
    assert not stopped
    client.post("/api/stop", headers=OURS)
    assert stopped


def test_change_add_move_and_undo(client: TestClient, studio: Studio) -> None:
    start = line(studio, BULLET)["start"]
    place = {"start": start, "old": BULLET}
    state = client.post("/api/add", json=place | {"kind": "bullet", "text": "New"}).json()
    assert "New" in [found["text"] for found in state["lines"]]
    client.post("/api/move", json=place | {"step": 1})
    markdown = studio.cv_path.read_text(encoding="utf-8")
    assert markdown.index("- New") < markdown.index(BULLET)
    client.post("/api/undo")
    new = client.post("/api/change", json=place | {"new": "Forecasts tides"}).json()
    assert "Forecasts tides" in [found["text"] for found in new["lines"]]


def test_design_photo_letter_and_text(client: TestClient) -> None:
    state = client.post("/api/design", json={"template": "sidebar"}).json()
    assert (state["design"]["template"], state["design"]["font"]) == ("sidebar", "sans")
    assert client.post("/api/design", json={"color": "red"}).status_code == 400
    assert client.get("/template/banner.png").content.startswith(b"\x89PNG")
    assert client.get("/template/nothing.png").status_code == 400
    assert client.get("/photo.jpg").status_code == 404
    assert client.post("/api/photo", content=b"no photo").status_code == 400
    assert client.get("/cv.txt").text.startswith("Jamie de Vries\n\nRotterdam | 06")
    assert client.get("/letter.pdf").status_code == 404
    client.post("/api/vacancy", json={"title": "Analyst", "text": "SQL"})
    letter = client.post("/api/letter", json={"text": "Hello"}).json()["letter"]
    assert (letter["text"], letter["pages"]) == ("Hello\n", 1)
    assert client.get("/letter.pdf").content.startswith(b"%PDF")
    assert client.get("/letter/0.png").content.startswith(b"\x89PNG")


def test_a_problem_is_explained(client: TestClient) -> None:
    answer = client.post("/api/change", json={"start": 0, "old": "gone", "new": "x"})
    assert answer.status_code == 400
    assert "somewhere else" in answer.json()["error"]


def test_cards_and_notes(client: TestClient) -> None:
    card = {"title": "Talk", "kind": "story", "body": "I gave a talk", "private": True}
    state = client.post("/api/card", json=card).json()
    assert [found["title"] for found in state["cards"]] == ["Tide Tracker", "Talk"]
    state = client.post("/api/card/delete", json={"card": "talk"}).json()
    assert len(state["cards"]) == 1
    state = client.post("/api/file", params={"name": "cv.txt"}, content=b"Old CV").json()
    assert state["notes"][0]["id"] == state["added"]
    assert client.post("/api/note/finish", json={"note": state["added"]}).json()["notes"] == []


def test_a_job_can_be_answered_and_skipped(client: TestClient, studio: Studio) -> None:
    [first, *_] = client.get("/api/state").json()["jobs"]
    place = {"start": first["start"], "old": first["text"]}
    assert "API key" in client.post("/api/job/rewrite", json=place).json()["error"]
    about = {"heading": first["text"], "question": "How many?"}
    state = client.post("/api/job/answer", json=about | {"answer": "Nine"}).json()
    assert state["jobs"][0]["fresh"]
    skipped = client.post("/api/job/skip", json={"heading": first["text"], "item": "x"})
    assert skipped.status_code == 200
    used = client.post("/api/job/use", json={"heading": first["text"], "proposals": ["x"]})
    assert used.status_code == 400


def test_the_path_and_the_skipped_ideas(client: TestClient, studio: Studio) -> None:
    for step in ("ask", "propose", "look"):
        assert "API key" in client.post(f"/api/improve/{step}", json={}).json()["error"]
    idea = studio.rejected.add(studio.cv_path, "new", "", "Won a prize")
    state = client.post("/api/rejected/why", json={"idea": idea, "why": "untrue"}).json()
    assert [(found["text"], found["why"]) for found in state["rejected"]] == [
        ("Won a prize", "untrue")
    ]
    assert client.post("/api/rejected/allow", json={"idea": idea}).json()["rejected"] == []


def test_a_deleted_card_and_vacancy_come_back(client: TestClient) -> None:
    deleted = client.post("/api/card/delete", json={"card": "tide-tracker"}).json()
    assert deleted["cards"] == []
    place = {"deleted": deleted["deleted"], "card": "tide-tracker"}
    [card] = client.post("/api/card/restore", json=place).json()["cards"]
    assert card["title"] == "Tide Tracker"
    client.post("/api/vacancy", json={"title": "Analyst", "text": "SQL"})
    deleted = client.post("/api/vacancy/delete", json={"vacancy": "analyst"}).json()
    assert deleted["vacancies"] == []
    place = {"deleted": deleted["deleted"], "vacancy": "analyst"}
    [vacancy] = client.post("/api/vacancy/restore", json=place).json()["vacancies"]
    assert vacancy["title"] == "Analyst"


def test_other_websites_cannot_use_the_studio(studio: Studio) -> None:
    app = create_app(studio, 8377)
    assert TestClient(app, base_url="http://evil.example").get("/api/state").status_code == 403
    assert TestClient(app, base_url=HOST).post("/api/undo").status_code == 403


def test_the_phone_can_add_notes_and_nothing_else(studio: Studio, tmp_path: Path) -> None:
    key = phone_key(tmp_path)
    assert phone_key(tmp_path) == key
    phone = TestClient(create_phone_app(studio, key))
    assert phone.get("/", params={"key": key}).status_code == 200
    assert phone.post("/note", params={"key": key}, content=b"Ik deed iets").json()["saved"]
    assert [(n.source, n.text) for n in studio.inbox.notes()] == [("phone", "Ik deed iets")]
    for path in ("/api/state", "/api/knowledge", "/cv.pdf", "/page/0.png"):
        assert phone.get(path, params={"key": key}).status_code == 404
    assert phone.get("/").status_code == 403
    assert phone.post("/note", params={"key": "wrong"}, content=b"x").status_code == 403


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def test_the_page_for_the_phone_can_be_turned_on_and_off(
    studio: Studio, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("cvbuilder.phone.local_address", lambda: "127.0.0.1")
    monkeypatch.setattr("cvbuilder.phone.NETWORK", "127.0.0.1")  # no question from the firewall
    page = PhonePage(studio, tmp_path, free_port())
    page.start()
    page.start()  # a second click does nothing
    link = studio.state()["phone"]
    with urllib.request.urlopen(link, timeout=5) as answer:
        assert b"What did you do?" in answer.read()
    assert b"<svg" in page.qr_code()
    with pytest.raises(ValueError, match="another program"):
        PhonePage(studio, tmp_path, page.port).start()
    page.stop()
    assert studio.state()["phone"] == ""
    with pytest.raises(OSError):
        urllib.request.urlopen(link, timeout=2)


def test_word_backup_and_versions(client: TestClient, studio: Studio) -> None:
    word = client.get("/cv.docx")
    assert word.content.startswith(b"PK")
    assert "Jamie%20de%20Vries%20-%20CV.docx" in word.headers["content-disposition"]
    saved = client.post("/api/backup")
    assert saved.headers["x-file-name"].endswith(".zip")
    assert client.post("/api/backup/restore", content=saved.content).json()["lastBackup"]
    client.post("/api/vacancy", json={"title": "AI Engineer", "text": "Python"})
    client.post("/api/open", json={"vacancy": ""})
    place = {"start": line(studio, BULLET)["start"], "old": BULLET}
    client.post("/api/change", json=place | {"new": "Forecasts tides"})
    state = client.post("/api/open", json={"vacancy": "ai-engineer"}).json()
    [update] = state["versions"]["updates"]
    used = client.post("/api/update/use", json={"update": update["id"]}).json()
    assert used["versions"]["updates"] == []
    assert client.post("/api/translate").status_code == 400  # there is no key
    assert client.get("/phone.svg").status_code == 400  # it is off


def test_a_large_upload_is_refused(client: TestClient) -> None:
    answer = client.post("/api/file", params={"name": "a.txt"}, content=b"x" * 20_000_001)
    assert "20 MB" in answer.json()["error"]


def test_settings_can_be_changed_but_keys_are_not_shown(client: TestClient) -> None:
    wrong = client.post("/api/settings/key", json={"provider": "claude", "key": "not-a-key"})
    assert wrong.status_code == 400
    assert "not-a-key" not in wrong.text
    assert client.post("/api/settings/limit", json={"dollars": 5}).json()["limit"] == 5
    assert client.get("/api/state").json()["costs"]["limit"] == 5
    phone = TestClient(create_phone_app(None, "secret"))
    assert phone.get("/api/settings?key=secret").status_code == 404
