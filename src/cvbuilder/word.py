"""Write the CV as a Word file, for recruiters and websites that ask for one.

The layout is simple on purpose: one column with real headings and bullets, so every program can
read it and a recruiter can change it.
"""

import io

from docx import Document
from docx.enum.text import WD_TAB_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.text.paragraph import Paragraph
from docx.text.run import Run

from cvbuilder.design import Design
from cvbuilder.document import Block, Span, name_of

FONT = "Calibri"  # every Word has it, unlike the fonts of the templates
STYLES = {
    "name": "Title",
    "section": "Heading 1",
    "entry": "Heading 2",
    "role": "Heading 3",
    "bullet": "List Bullet",
    "text": "Normal",
}
# Size, space above and space below, in points.
SIZES = {
    "Title": (22, 0, 2),
    "Heading 1": (13, 12, 3),
    "Heading 2": (11, 7, 0),
    "Heading 3": (10.5, 3, 1),
    "List Bullet": (10.5, 0, 1),
    "Normal": (10.5, 0, 3),
}
MARGIN = Cm(2)
PAGE_WIDTH, PAGE_HEIGHT = Cm(21), Cm(29.7)


def to_word(blocks: list[Block], design: Design) -> bytes:
    """The CV as the content of a .docx file."""
    document = Document()
    name = name_of(blocks)
    document.core_properties.author = name
    document.core_properties.title = f"{name} - CV"
    document.core_properties.comments = ""
    _set_up(document, RGBColor.from_string(design.color[1:].upper()))
    for block in blocks:
        paragraph = document.add_paragraph(style=STYLES[block.kind])
        for span in block.left:
            _add(paragraph, span)
        if block.right:
            stop = PAGE_WIDTH - 2 * MARGIN
            paragraph.paragraph_format.tab_stops.add_tab_stop(stop, WD_TAB_ALIGNMENT.RIGHT)
            paragraph.add_run("\t")
            for span in block.right:
                _add(paragraph, span)
    content = io.BytesIO()
    document.save(content)
    return content.getvalue()


def _set_up(document, color: RGBColor) -> None:
    """The page and the styles, so changing a style in Word changes the whole CV."""
    page = document.sections[0]
    page.page_width, page.page_height = PAGE_WIDTH, PAGE_HEIGHT
    page.left_margin = page.right_margin = page.top_margin = page.bottom_margin = MARGIN
    for name, (size, above, below) in SIZES.items():
        style = document.styles[name]
        style.font.name, style.font.size = FONT, Pt(size)
        fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
        for theme in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            fonts.attrib.pop(qn(f"w:{theme}"), None)  # a theme font would win from ours
        style.paragraph_format.space_before = Pt(above)
        style.paragraph_format.space_after = Pt(below)
        style.paragraph_format.line_spacing = 1.05
        if name in ("Title", "Heading 1"):
            style.font.color.rgb, style.font.bold = color, True
        elif name.startswith("Heading"):
            style.font.color.rgb, style.font.bold = RGBColor(0, 0, 0), False
    title = document.styles["Title"].element.get_or_add_pPr()
    for line in title.findall(qn("w:pBdr")):
        title.remove(line)  # the blue line of the standard Word title
    for name in ("Heading 1", "Heading 2", "Heading 3"):
        document.styles[name].paragraph_format.keep_with_next = True


def _add(paragraph: Paragraph, span: Span) -> None:
    if not span.url:
        _style(paragraph.add_run(span.text), span)
        return
    # The library has no function for links, so this writes the element that Word uses.
    link = OxmlElement("w:hyperlink")
    to = paragraph.part.relate_to(span.url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    link.set(qn("r:id"), to)
    element = OxmlElement("w:r")
    link.append(element)
    paragraph._p.append(link)
    run = Run(element, paragraph)
    run.text = span.text
    run.font.underline = True
    _style(run, span)


def _style(run: Run, span: Span) -> None:
    if span.bold:
        run.bold = True
    if span.italic:
        run.italic = True
