import io
import zipfile
from pathlib import Path

import pytest

from cvbuilder.files import read_text
from cvbuilder.inbox import Inbox
from cvbuilder.knowledge import KnowledgeBase, read_card, slug


@pytest.fixture
def knowledge(tmp_path: Path) -> KnowledgeBase:
    return KnowledgeBase(tmp_path / "knowledge")


def test_a_card_survives_saving_and_reading(knowledge: KnowledgeBase) -> None:
    card = knowledge.save("Stock: the report", "work", "- 6 warehouses\n", "since 2025", True)
    assert card.id == "stock-the-report"
    assert knowledge.cards() == [card]


def test_two_cards_with_the_same_title_are_kept_apart(knowledge: KnowledgeBase) -> None:
    ids = {knowledge.save("Report", "work", body).id for body in ("a", "b")}
    assert ids == {"report", "report-2"}


def test_private_cards_never_go_to_an_ai(knowledge: KnowledgeBase) -> None:
    knowledge.save("Open", "work", "you may know this")
    knowledge.save("Secret", "work", "nobody may know this", private=True)
    assert "you may know this" in knowledge.for_ai()
    assert "nobody" not in knowledge.for_ai()
    assert "Secret" not in knowledge.for_ai()


@pytest.mark.parametrize("value", ["yes", "Yes", "true", "ye"])
def test_a_card_is_private_when_in_doubt(value: str) -> None:
    assert read_card("x", f"---\ntitle: X\nprivate: {value}\n---\ntext").private


def test_a_plain_markdown_file_is_a_card_too() -> None:
    card = read_card("my-first-job", "I sold shoes.")
    assert (card.title, card.body, card.private) == ("My first job", "I sold shoes.", False)


def test_a_deleted_card_can_be_found_back(knowledge: KnowledgeBase) -> None:
    card = knowledge.save("Report", "work", "a")
    knowledge.delete(card.id)
    assert knowledge.cards() == []
    assert (knowledge.folder / "deleted" / "report.md").exists()


def test_deleted_cards_can_be_put_back(knowledge: KnowledgeBase) -> None:
    first = knowledge.delete(knowledge.save("Report", "work", "a").id)
    second = knowledge.delete(knowledge.save("Report", "work", "b").id)
    knowledge.restore(first, "report")
    knowledge.restore(second, "report")  # that id is taken now, so this one gets another
    assert {card.id: card.body for card in knowledge.cards()} == {"report": "a", "report-2": "b"}
    with pytest.raises(ValueError, match="not there any more"):
        knowledge.restore(first, "report")
    with pytest.raises(ValueError, match="not a card"):
        knowledge.restore("../report", "report")


def test_a_card_id_cannot_point_outside_the_folder(knowledge: KnowledgeBase) -> None:
    with pytest.raises(ValueError, match="not a card"):
        knowledge.get("../cv")


def test_slug() -> None:
    assert slug("Café Réunion!") == "cafe-reunion"
    assert slug("???") == "card"


def test_a_note_is_kept_after_it_is_done(tmp_path: Path) -> None:
    inbox = Inbox(tmp_path)
    note = inbox.add("  I did a thing ", "typed")
    assert [n.text for n in inbox.notes()] == ["I did a thing"]
    inbox.finish(note.id)
    assert inbox.notes() == []
    assert (tmp_path / "done" / f"{note.id}.json").exists()
    with pytest.raises(ValueError, match="empty"):
        inbox.add(" ", "typed")


def test_text_of_a_word_file() -> None:
    content = io.BytesIO()
    space = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    with zipfile.ZipFile(content, "w") as archive:
        archive.writestr(
            "word/document.xml",
            f'<w:document xmlns:w="{space}"><w:p><w:r><w:t>Hello </w:t></w:r><w:r><w:t>you</w:t>'
            "</w:r></w:p><w:p><w:r><w:t>Bye</w:t></w:r></w:p></w:document>",
        )
    assert read_text("cv.docx", content.getvalue()) == "Hello you\nBye"


@pytest.mark.parametrize(
    ("name", "content"),
    [("a.exe", b"x"), ("a.txt", b"  "), ("a.pdf", b"not a pdf"), ("a.docx", b"not a zip")],
)
def test_files_that_cannot_be_read_say_so(name: str, content: bytes) -> None:
    with pytest.raises(ValueError, match="use a|no text|cannot be read"):
        read_text(name, content)
