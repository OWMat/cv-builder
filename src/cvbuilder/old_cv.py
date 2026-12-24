"""Start from an old CV: its text becomes the Markdown of this app.

The AI only sees where headings and bullets are. The name and contact details are found here, by
plain code, and never leave this computer.
"""

import re

from cvbuilder.assistant import OldCV
from cvbuilder.lines import MARKS, one_line
from cvbuilder.privacy import EMAIL, LINKEDIN, find_phones


def contact_line(text: str) -> str:
    """The first email address, phone number and LinkedIn page in a text, as a line for the CV."""
    parts = find_phones(text)[:1]
    if email := EMAIL.search(text):
        parts.append(f"[{email[0]}](mailto:{email[0]})")
    if linkedin := LINKEDIN.search(text):
        parts.append(f"[{linkedin[0]}](https://www.{linkedin[0]})")
    return " | ".join(parts)


def to_markdown(name: str, contact: str, old: OldCV) -> str:
    """The CV as a file."""
    rows = [f"# {name}", ""]
    if contact:
        rows += [contact, ""]
    previous = ""
    for line in old.lines:
        text, right = one_line(line.text), one_line(line.right)
        if not text:
            continue
        if right and line.kind in ("entry", "role"):
            text = f"{text} || {right}"
        if rows[-1] and (previous, line.kind) != ("bullet", "bullet"):
            rows.append("")
        rows.append(MARKS[line.kind] + re.sub(r"^(?:#+|[-•])\s+", "", text))
        previous = line.kind
    return "\n".join(rows) + "\n"
