import io
from pathlib import Path

from docx import Document

from cvbuilder.design import Design
from cvbuilder.document import parse
from cvbuilder.word import to_word

CV = Path(__file__).parent / "data" / "cv.md"


def test_the_word_file_has_the_whole_cv() -> None:
    blocks = parse(CV.read_text(encoding="utf-8"))
    document = Document(io.BytesIO(to_word(blocks, Design(color="#0b6157"))))
    texts = [paragraph.text.replace("\t", " ") for paragraph in document.paragraphs]
    assert texts == [block.text for block in blocks]
    styles = {paragraph.style.name for paragraph in document.paragraphs}
    assert {"Title", "Heading 1", "Heading 2", "Heading 3", "List Bullet"} <= styles
    assert str(document.styles["Heading 1"].font.color.rgb) == "0B6157"
    assert document.core_properties.author == "Jamie de Vries"
    links = [link.address for paragraph in document.paragraphs for link in paragraph.hyperlinks]
    assert links == ["mailto:jamie@example.com", "https://github.com/example"]
    assert any(run.bold and run.text == "Harbour Logistics" for run in document.paragraphs[3].runs)
