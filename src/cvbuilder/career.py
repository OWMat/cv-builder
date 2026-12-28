"""What the app knows about a career: the cards, and the notes that still have to be sorted."""

import threading
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

from cvbuilder import assistant, files
from cvbuilder.ai import AI
from cvbuilder.inbox import Inbox, Note
from cvbuilder.knowledge import KINDS, KnowledgeBase
from cvbuilder.lines import Line
from cvbuilder.privacy import without_contact

FIELDS = ("title", "kind", "when", "body")


class Career:
    """The knowledge base and its inbox. The AI proposes changes, and the user accepts them."""

    def __init__(self, personal: Path, ai: AI, lock: threading.RLock) -> None:
        self.knowledge = KnowledgeBase(personal / "knowledge")
        self.inbox = Inbox(personal / "inbox")
        self.ai = ai
        self.lock = lock

    def state(self) -> dict[str, Any]:
        """The cards and the open notes."""
        with self.lock:
            notes = [self._for_page(note) for note in self.inbox.notes()]
            cards = self.knowledge.for_page()
            return {"kinds": KINDS, "cards": cards, "notes": notes, "quietDays": self._quiet_days()}

    def _for_page(self, note: Note) -> dict[str, Any]:
        """A note, where a proposal says so when its card has another text by now."""
        shown = asdict(note)
        for change in shown["changes"]:
            card = self.knowledge.get(change["card"]) if change["card"] else None
            change["stale"] = (
                bool(change["card"]) and (card.body if card else "") != change["before"]
            )
        return shown

    def _quiet_days(self) -> int:
        """How many days ago something was last written down."""
        folders = (self.knowledge.folder, self.inbox.folder, self.inbox.folder / "done")
        written = [p.stat().st_mtime for f in folders for p in f.glob("*.*") if p.is_file()]
        return int((time.time() - max(written)) // 86_400) if written else 0

    def add_file(self, name: str, content: bytes) -> Note:
        """Put the text of a file in the inbox."""
        return self.inbox.add(files.read_text(name, content), f"file {name}")

    def sort_note(self, note_id: str, owner: str) -> None:
        """Let the AI propose where a note belongs. Contact details in it stay here."""
        self.ai.ready("file")
        note = self.inbox.get(note_id)
        text = without_contact(note.text, owner)
        filing = assistant.sort_note(self.ai, self.knowledge, note, text)
        with self.lock:
            note = self.inbox.get(note_id)
            note.sorted, note.questions = True, filing.questions
            note.changes = []
            for change in filing.changes:
                card = self.knowledge.get(change.card) if change.card else None
                if card and card.private:
                    card = None  # the AI cannot know this card, so it cannot change it
                before = card.body if card else ""
                known = card.id if card else ""
                note.changes.append(change.model_dump() | {"card": known, "before": before})
            self.inbox.save(note)

    def accept(self, note_id: str, position: int, edited: dict[str, Any]) -> None:
        """Put one proposed change in the knowledge base, as the user left it."""
        with self.lock:
            note = self.inbox.get(note_id)
            change = self._proposal(note, position) | edited
            card = self.knowledge.get(change["card"]) if change["card"] else None
            if card and card.body != change["before"]:
                raise ValueError("this card was changed in the meantime: sort the note again")
            self.knowledge.save(
                **{name: change[name] for name in FIELDS},
                private=card.private if card else False,
                card_id=card.id if card else "",
            )
            self._drop_proposal(note, position)

    def accept_all(self, note_id: str) -> None:
        """Accept every change that is proposed for a note."""
        with self.lock:
            for _ in self.inbox.get(note_id).changes:
                self.accept(note_id, 0, {})

    def skip(self, note_id: str, position: int) -> None:
        """Leave out one proposed change."""
        with self.lock:
            note = self.inbox.get(note_id)
            self._proposal(note, position)
            self._drop_proposal(note, position)

    def interview(self, cv: list[Line]) -> list[dict[str, str]]:
        """Questions that would make the knowledge base richer."""
        self.ai.ready("file")
        questions = assistant.interview(self.ai, self.knowledge, cv)
        return [question.model_dump() for question in questions]

    @staticmethod
    def _proposal(note: Note, position: int) -> dict[str, Any]:
        if not 0 <= position < len(note.changes):
            raise ValueError("this proposal is already done")
        return note.changes[position]

    def _drop_proposal(self, note: Note, position: int) -> None:
        del note.changes[position]
        self.inbox.save(note)
        if not note.changes and not note.questions:
            self.inbox.finish(note.id)
