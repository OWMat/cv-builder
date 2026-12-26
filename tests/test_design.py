import io
import json
from pathlib import Path

import pytest
from pypdf import PdfReader

from cvbuilder import design, render
from cvbuilder.design import TEMPLATES, Design, load_design, save_design
from cvbuilder.document import parse

CV = parse((Path(__file__).parent / "data" / "cv.md").read_text(encoding="utf-8"))
# The smallest JPEG that Typst accepts: one grey dot.
DOT = bytes.fromhex(
    "ffd8ffe000104a46494600010100000100010000ffdb0043000302020302020303030304030304050805050404"
    "050a070706080c0a0c0c0b0a0b0b0d0e12100d0e110e0b0b1016101113141515150c0f171816141812141514ff"
    "c0000b080001000101011100ffc40014000100000000000000000000000000000009ffc4001410010000000000"
    "0000000000000000000000ffda0008010100003f0054dfffd9"
)


@pytest.mark.parametrize("photo", [None, DOT])
@pytest.mark.parametrize("template", TEMPLATES)
def test_every_template_shows_all_text(template: str, photo: bytes | None) -> None:
    look = Design().change(template=template, color="#1f4e79", photo=True)
    made = render.render(CV, look, photo)
    assert (len(made.pages), made.warnings) == (1, [])
    assert render.thumbnail(CV, look, photo).startswith(b"\x89PNG")


@pytest.mark.parametrize("template", TEMPLATES)
def test_software_reads_your_work_before_your_skills(template: str) -> None:
    text = "\n\n## Skills\n\nPython"
    markdown = (Path(__file__).parent / "data" / "cv.md").read_text(encoding="utf-8") + text
    made = render.render(parse(markdown), Design().change(template=template))
    read = "".join(page.extract_text() for page in PdfReader(io.BytesIO(made.pdf)).pages)
    assert read.index("Harbour Logistics") < read.index("Python")


def test_a_line_over_two_pages_has_two_places() -> None:
    made = render.render(parse("# Jamie\n\n## Work\n\n" + "word " * 4000))
    pages = [place.page for place in made.places if place.line == 2]
    assert len(made.pages) > 1
    assert pages[:2] == [0, 1] or pages == [0, len(made.pages) - 1]


def test_a_template_brings_its_usual_look() -> None:
    modern = Design().change(template="modern")
    assert (modern.font, modern.color) == ("sans", "#1f3a5f")
    assert modern.change(template="classic") == Design()


def test_a_chosen_colour_stays_with_another_template() -> None:
    chosen = Design().change(color="#123456").change(template="modern")
    assert (chosen.font, chosen.color) == ("sans", "#123456")


@pytest.mark.parametrize("wrong", [{"template": "../x"}, {"color": "red"}, {"font": "Comic"}])
def test_an_unknown_design_is_refused(wrong: dict[str, str]) -> None:
    with pytest.raises(ValueError, match="does not exist"):
        Design().change(**wrong)


def test_a_damaged_design_file_gives_the_normal_look(tmp_path: Path) -> None:
    cv = tmp_path / "cv.md"
    save_design(cv, Design().change(template="banner"))
    assert load_design(cv).template == "banner"
    for text in ("{", json.dumps({"template": "gone"}), "[]"):
        design.design_path(cv).write_text(text, encoding="utf-8")
        assert load_design(cv) == Design()


def test_only_a_jpeg_is_kept_as_a_photo(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="cannot be read"):
        design.save_photo(tmp_path / "photo.jpg", b"<svg>")
