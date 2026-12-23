"""The inbox: rough notes that still have to find a place in the knowledge base.

A note is saved before any AI looks at it, so a thought is never lost. The AI then proposes changes
to the cards, and nothing changes until the user accepts them.
"""

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

NOTE_ID = re.compile(r"\d{8}-\d{6}-\d{6}")


@dataclass
class Note:
    """A rough note, with the changes the AI proposes and the questions it still has."""

    id: str
    source: str
    text: str
    sorted: bool = False
    changes: list[dict[str, Any]] = field(default_factory=list)
    questions: list[str] = field(default_factory=list)


class Inbox:
    """The folder with the notes. Notes that are done move to the folder `done`."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def notes(self) -> list[Note]:
        """All open notes, newest first."""
        return [self._read(path) for path in sorted(self.folder.glob("*.json"), reverse=True)]

    def get(self, note_id: str) -> Note:
        """One open note."""
        path = self._path(note_id)
        if not path.exists():
            raise ValueError("this note is already done")
        return self._read(path)

    def add(self, text: str, source: str) -> Note:
        """Save a new note."""
        if not text.strip():
            raise ValueError("the note is empty")
        note = Note(datetime.now().strftime("%Y%m%d-%H%M%S-%f"), source, text.strip())
        self.save(note)
        return note

    def save(self, note: Note) -> None:
        """Write a note to its file."""
        self.folder.mkdir(parents=True, exist_ok=True)
        text = json.dumps(asdict(note), ensure_ascii=False, indent=2)
        self._path(note.id).write_text(text + "\n", encoding="utf-8", newline="\n")

    def finish(self, note_id: str) -> None:
        """Put a note away. The original words stay in the folder `done`."""
        path = self._path(note_id)
        if path.exists():
            done = self.folder / "done"
            done.mkdir(exist_ok=True)
            path.replace(done / path.name)

    @staticmethod
    def _read(path: Path) -> Note:
        return Note(**json.loads(path.read_text(encoding="utf-8")))

    def _path(self, note_id: str) -> Path:
        if not NOTE_ID.fullmatch(note_id):
            raise ValueError("this is not a note")
        return self.folder / f"{note_id}.json"
