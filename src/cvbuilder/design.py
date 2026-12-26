"""How a CV looks: the template, colour, letters and photo.

The design is kept next to the CV, in `<cv>.design.json`, so the text stays plain Markdown and every
vacancy can have a look of its own.
"""

import json
import re
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

TEMPLATES = {
    "classic": "Classic",
    "modern": "Modern",
    "timeline": "Timeline",
    "sidebar": "Sidebar",
    "banner": "Banner",
    "swiss": "Swiss",
    "column": "Column",
    "bold": "Bold",
    "academic": "Academic",
}
# The academic letters are those of LaTeX. Typst brings them, and the serif ones, along.
FONTS = {
    "serif": "Libertinus Serif",
    "sans": "Source Sans 3",
    "academic": "New Computer Modern",
}
# What a template looks like until the user chooses something else.
USUAL = {
    "classic": {"font": "serif", "color": "#000000"},
    "modern": {"font": "sans", "color": "#1f3a5f"},
    "timeline": {"font": "sans", "color": "#0b6157"},
    "sidebar": {"font": "sans", "color": "#7a2436"},
    "banner": {"font": "sans", "color": "#1f3a5f"},
    "swiss": {"font": "sans", "color": "#c2261c"},
    "column": {"font": "sans", "color": "#22313f"},
    "bold": {"font": "sans", "color": "#1d4ed8"},
    "academic": {"font": "academic", "color": "#000000"},
}
COLOR = re.compile(r"#[0-9a-f]{6}")
JPEG_START = b"\xff\xd8\xff"


@dataclass(frozen=True)
class Design:
    """The choices for one CV. Without any, it looks classic."""

    template: str = "classic"
    color: str = "#000000"
    font: str = "serif"
    photo: bool = False

    def __post_init__(self) -> None:
        known = self.template in TEMPLATES and self.font in FONTS
        if not known or not COLOR.fullmatch(self.color):
            raise ValueError("this design does not exist")

    def change(self, **choices: Any) -> "Design":
        """The same design with other choices.

        A new template brings its usual letters and colour, unless the user chose other ones.
        """
        now = asdict(self)
        for name, usual in USUAL[self.template].items():
            if now[name] == usual:
                now[name] = USUAL.get(choices.get("template", self.template), {}).get(name, usual)
        return Design(**(now | choices))


def design_path(cv_path: Path) -> Path:
    """The file with the design of a CV."""
    return cv_path.with_suffix(".design.json")


def load_design(cv_path: Path) -> Design:
    """The design of a CV. A file that cannot be used counts as no choices."""
    path = design_path(cv_path)
    if not path.exists():
        return Design()
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        return Design(**{field.name: saved[field.name] for field in fields(Design)})
    except (ValueError, KeyError, TypeError):
        return Design()


def save_design(cv_path: Path, design: Design) -> None:
    """Keep the design next to the CV."""
    text = json.dumps(asdict(design), indent=2) + "\n"
    design_path(cv_path).write_text(text, encoding="utf-8", newline="\n")


def save_photo(path: Path, content: bytes) -> None:
    """Keep a photo. The page has cut it to a square, so its hidden location data is gone."""
    if not content.startswith(JPEG_START):
        raise ValueError("this photo cannot be read")
    path.write_bytes(content)
