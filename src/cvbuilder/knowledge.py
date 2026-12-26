"""The knowledge base: everything about a career, as one Markdown file ("card") per subject.

A card is easy to read and edit without this app:

    ---
    title: Central stock report
    kind: work
    when: since March 2025
    private: no
    ---
    What I did, for whom, and what changed because of it.

Private cards stay on this computer: they are never part of a request to an AI model.
"""

import re
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path

KINDS = {
    "profile": "About me",
    "work": "Work",
    "project": "Projects",
    "education": "Education",
    "skill": "Skills",
    "story": "Stories",
    "preference": "My CV preferences",
}
CARD_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
FRONT_MATTER = re.compile(r"\A---\n(?P<head>.*?)\n---\n?(?P<body>.*)\Z", re.DOTALL)


@dataclass(frozen=True)
class Card:
    """One subject in the knowledge base. The id is the file name, and never changes."""

    id: str
    title: str
    kind: str
    body: str
    when: str = ""
    private: bool = False

    def to_markdown(self) -> str:
        """The card as it is saved."""
        private = "yes" if self.private else "no"
        head = f"title: {self.title}\nkind: {self.kind}\nwhen: {self.when}\nprivate: {private}"
        return f"---\n{head}\n---\n{self.body.strip()}\n"


def read_card(card_id: str, markdown: str) -> Card:
    """Read a card. A file without a heading block is fine too: the file name is the title."""
    match = FRONT_MATTER.match(markdown.replace("\r\n", "\n"))
    head = {}
    if match:
        pairs = (line.partition(":") for line in match["head"].splitlines())
        head = {name.strip().lower(): value.strip() for name, _, value in pairs}
    return Card(
        id=card_id,
        title=head.get("title") or card_id.replace("-", " ").capitalize(),
        kind=head["kind"] if head.get("kind") in KINDS else "story",
        body=(match["body"] if match else markdown).strip(),
        when=head.get("when", ""),
        # When in doubt, a card is private: a typing mistake must not send it to an AI model.
        private=head.get("private", "no").lower() != "no",
    )


def slug(title: str) -> str:
    """A title as a file name: "Café Réunion!" becomes "cafe-reunion"."""
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:60].strip("-") or "card"


class KnowledgeBase:
    """The folder with all cards."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def cards(self) -> list[Card]:
        """All cards, in the order of the kinds."""
        cards = [
            read_card(path.stem, path.read_text(encoding="utf-8"))
            for path in self.folder.glob("*.md")
        ]
        order = list(KINDS)
        return sorted(cards, key=lambda card: (order.index(card.kind), card.title.lower()))

    def get(self, card_id: str) -> Card | None:
        """One card, or None when it does not exist."""
        path = self._path(card_id)
        return read_card(card_id, path.read_text(encoding="utf-8")) if path.exists() else None

    def save(
        self, title: str, kind: str, body: str, when: str = "", private: bool = False, card_id=""
    ) -> Card:
        """Add a card, or change the one with this id."""
        title, when = " ".join(title.split()), " ".join(when.split())
        if not title or kind not in KINDS:
            raise ValueError("a card needs a title and a kind")
        card = Card(card_id or self._new_id(title), title, kind, body.strip(), when, private)
        self.folder.mkdir(parents=True, exist_ok=True)
        self._path(card.id).write_text(card.to_markdown(), encoding="utf-8", newline="\n")
        return card

    def delete(self, card_id: str) -> str:
        """Move a card to the folder `deleted`, and give the name it has there."""
        path = self._path(card_id)
        if not path.exists():
            return ""
        deleted = KnowledgeBase(self.folder / "deleted")
        deleted.folder.mkdir(exist_ok=True)
        name = deleted._new_id(card_id)
        path.replace(deleted._path(name))
        return name

    def restore(self, deleted: str, card_id: str) -> None:
        """Put a deleted card back, under its old id unless another card has that now."""
        path = KnowledgeBase(self.folder / "deleted")._path(deleted)
        if not path.exists():
            raise ValueError("this card is not there any more")
        self._path(card_id)  # refuses anything that is not a card
        path.replace(self._path(self._new_id(card_id)))

    def for_ai(self) -> str:
        """All cards that are not private, as text for an AI model."""
        parts = []
        for card in self.cards():
            if not card.private:
                head = f'id="{card.id}" kind="{card.kind}" title="{card.title}" when="{card.when}"'
                parts.append(f"<card {head}>\n{card.body}\n</card>")
        return "\n".join(parts) or "(empty)"

    def for_page(self) -> list[dict]:
        """All cards, for the studio."""
        return [asdict(card) for card in self.cards()]

    def _path(self, card_id: str) -> Path:
        if not CARD_ID.fullmatch(card_id):
            raise ValueError("this is not a card")
        return self.folder / f"{card_id}.md"

    def _new_id(self, title: str) -> str:
        base = slug(title)
        card_id, number = base, 2
        while (self.folder / f"{card_id}.md").exists():
            card_id, number = f"{base}-{number}", number + 1
        return card_id
