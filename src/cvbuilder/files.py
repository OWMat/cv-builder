"""Read the text of a file someone drops in, such as an old CV or a thesis."""

import io
import zipfile
from pathlib import PurePath
from xml.etree import ElementTree

from pypdf import PdfReader
from pypdf.errors import PyPdfError

WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _pdf_text(content: bytes) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(content)).pages)


def _word_text(content: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        root = ElementTree.fromstring(archive.read("word/document.xml"))
    paragraphs = root.iter(f"{WORD}p")
    return "\n".join("".join(part.text or "" for part in p.iter(f"{WORD}t")) for p in paragraphs)


def read_text(name: str, content: bytes) -> str:
    """The text of a PDF, Word or plain text file."""
    suffix = PurePath(name).suffix.lower()
    try:
        if suffix == ".pdf":
            text = _pdf_text(content)
        elif suffix == ".docx":
            text = _word_text(content)
        elif suffix in (".txt", ".md"):
            text = content.decode("utf-8", errors="replace")
        else:
            raise ValueError("use a PDF, Word (.docx), or text file")
    except (PyPdfError, zipfile.BadZipFile, KeyError, ElementTree.ParseError) as error:
        raise ValueError(f"{name} cannot be read") from error
    if not text.strip():
        raise ValueError(f"{name} has no text in it; a scan is only a picture of text")
    return text.strip()
