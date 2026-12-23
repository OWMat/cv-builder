"""The studio: one CV that is being improved, next to the knowledge base.

The CV stays plain Markdown. Everything around it (options, requests, points to check) lives in
`<cv>.studio.json`, matched on the text of the line.
"""

import json
import secrets
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Any

from cvbuilder import assistant, files, lines
from cvbuilder.build import build
from cvbuilder.claude import Claude, Costs
from cvbuilder.inbox import Inbox, Note
from cvbuilder.knowledge import KINDS, KnowledgeBase
from cvbuilder.settings import setting
from cvbuilder.vacancies import Vacancies, vacancy_text

Entry = dict[str, Any]


def _write_json(path: Path, content: object) -> None:
    text = json.dumps(content, ensure_ascii=False, indent=2)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


class Studio:
    """Everything the page can do. AI requests run outside the lock, so the page keeps working."""

    def __init__(self, cv_path: Path, personal: Path, ai: Claude | None) -> None:
        self.general_cv = self.cv_path = cv_path
        self.vacancies = Vacancies(personal / "vacancies")
        self.vacancy = ""  # the id of the vacancy that is open, empty for the general CV
        self.knowledge = KnowledgeBase(personal / "knowledge")
        self.inbox = Inbox(personal / "inbox")
        self.ai = ai
        self.costs = Costs(personal / "ai-costs.json")
        if ai:
            ai.on_cost = self._add_cost
        self.limit = float(setting("MONTHLY_LIMIT", "10"))
        self.phone_link: str | None = None
        self.lock = threading.RLock()
        self.history: list[tuple[str, str, str, str]] = []  # CV before and after, old and new text
        self.pages: list[bytes] = []
        self.pdf_path: Path | None = None
        self.version = 0
        self.warnings: list[str] = []
        self._rebuild()

    # --- The CV -------------------------------------------------------------------------------

    def state(self) -> dict[str, Any]:
        """Everything the page shows about the CV."""
        with self.lock:
            markdown, entries = self._load()
            found = []
            current = lines.read(markdown)
            header = assistant.header_size(current)
            for number, line in enumerate(current):
                entry = self._entry(entries, line.text)
                found.append(asdict(line) | entry | {"contact": number < header})
            return {
                "vacancy": self.vacancy,
                "vacancies": self.vacancies.titles(),
                "lines": found,
                "warnings": self.warnings,
                "review": self._review(),
                "pages": len(self.pages),
                "version": self.version,
                "canUndo": bool(self.history),
                "ai": self.ai.payment if self.ai else "",
                "costs": self.costs.this_month() | {"limit": self.limit},
                "notes": len(self.inbox.notes()),
                "phone": self.phone_link,
            }

    def change(self, start: int, old: str, new: str, option_id: str = "") -> None:
        """Use another wording: an option, or the user's own. The old one stays as an option."""
        new = lines.one_line(new)
        with self.lock:
            markdown, entries = self._load()
            changed = lines.replace(markdown, start, old, new)
            if new and new != old:
                entry = self._entry(entries, old)
                known = {option["text"]: option for option in entry["options"]}
                if old not in known:
                    entry["options"].append(self._option(old, guesses=entry["unsure"]))
                chosen = next((o for o in entry["options"] if o["id"] == option_id), None)
                chosen = chosen or known.get(new)
                if chosen is None:
                    chosen = self._option(new)
                    entry["options"].append(chosen)
                entry |= {"line": new, "tip": "", "unsure": chosen["guesses"]}
            self._save(markdown, changed, entries, old, new)

    def add(self, start: int, old: str, kind: str, text: str) -> None:
        """Add a line below another one."""
        with self.lock:
            markdown, entries = self._load()
            self._save(markdown, lines.insert(markdown, start, old, kind, text), entries)

    def move(self, start: int, old: str, step: int) -> None:
        """Move a line up or down."""
        with self.lock:
            markdown, entries = self._load()
            self._save(markdown, lines.move(markdown, start, old, step), entries)

    def undo(self) -> None:
        """Take back the last change to the CV. Options that were added since then stay."""
        with self.lock:
            if not self.history:
                return
            before, after, old, new = self.history.pop()
            markdown, entries = self._load()
            if markdown != after:
                self.history.clear()
                raise ValueError("the CV was changed somewhere else, so there is nothing to undo")
            if new and new != old:
                entry = self._entry(entries, new)
                options = {option["text"]: option for option in entry["options"]}
                entry |= {"line": old, "unsure": options[old]["guesses"] if old in options else []}
            self._write(before, entries)
            self._rebuild()

    def confirm(self, start: int, old: str, remember: bool) -> Note | None:
        """The user checked the guesses in a line. They can go to the inbox, to be remembered."""
        with self.lock:
            markdown, entries = self._load()
            entry = self._entry(entries, old)
            guesses, entry["unsure"] = entry["unsure"], []
            for option in entry["options"]:
                if option["text"] == old:
                    option["guesses"] = []
            self._write(markdown, entries)
            if not remember:
                return None
            checked = "".join(f"\n- {guess}" for guess in guesses)
            text = f"This line on my CV is true:\n{old}"
            return self.inbox.add(text + (f"\nNew in it:{checked}" if checked else ""), "CV line")

    def open(self, vacancy: str) -> None:
        """Work on the CV for a vacancy, or on the general CV when the id is empty."""
        with self.lock:
            self.cv_path = self.vacancies.cv_path(vacancy) if vacancy else self.general_cv
            self.vacancy = vacancy
            self.history.clear()
            self.pages, self.pdf_path = [], None
            self._rebuild()

    def add_vacancy(self, title: str, text: str) -> None:
        """Save a vacancy and open the CV for it."""
        with self.lock:
            cv = self.general_cv.read_text(encoding="utf-8")
            self.open(self.vacancies.add(title, text, cv))

    # --- AI for the CV ------------------------------------------------------------------------

    def suggest(self, start: int, old: str, ask: str) -> None:
        """Get new options for a line."""
        ai = self._ai()
        with self.lock:
            cv_path = self.cv_path  # the user may open another CV while the AI is writing
            markdown, entries = self._load()
            found = lines.read(markdown)
            line = next((x for x in found if x.start == start and x.text == old), None)
            if line is None:
                raise lines.ChangedElsewhere("this line was changed, so the page was refreshed")
            if found.index(line) < assistant.header_size(found):
                raise ValueError("your name and contact details are never sent to an AI")
            entry = self._entry(entries, old)
            if ask.strip():
                entry["asks"].append(ask.strip())
            elif entry["tip"]:
                entry["asks"].append(entry["tip"])
            asks = list(entry["asks"])
            earlier = [option["text"] for option in entry["options"] if option["text"] != old]
            self._write(markdown, entries)
        vacancy = vacancy_text(cv_path)
        options = assistant.suggest(ai, self.knowledge, found, line, asks, earlier, vacancy)
        round_id = secrets.token_hex(4)
        with self.lock:
            _, entries = self._load(cv_path)
            # The line may have another wording by now; then the old one is among its options.
            entry = next((e for e in entries if old in self._texts(e)), None)
            entry = entry or self._entry(entries, old)
            known = self._texts(entry)
            added = [
                self._option(option.text, option.reason, option.guesses, round_id)
                for option in options
                if option.text not in known
            ]
            entry["options"] += added
            _write_json(self._beside(cv_path, "studio"), entries)
        if not added:
            raise ValueError("the AI had no other wording")

    def review(self) -> None:
        """Let the AI read the whole CV, and put a tip at the lines that need one."""
        ai = self._ai()
        with self.lock:
            cv_path = self.cv_path
            found = lines.read(self._load()[0])
        result = assistant.review(ai, self.knowledge, found, vacancy_text(cv_path))
        with self.lock:
            markdown, entries = self._load(cv_path)
            current = {line.text for line in lines.read(markdown)}
            for entry in entries:
                entry["tip"] = ""
            for tip in result.tips:
                if 0 <= tip.line < len(found) and found[tip.line].text in current:
                    entry = self._entry(entries, found[tip.line].text)
                    entry["tip"] = f"{entry['tip']} {tip.tip}".strip()
            _write_json(self._beside(cv_path, "review"), result.model_dump(exclude={"tips"}))
            _write_json(self._beside(cv_path, "studio"), entries)

    # --- The knowledge base -------------------------------------------------------------------

    def knowledge_state(self) -> dict[str, Any]:
        """The cards and the open notes."""
        with self.lock:
            notes = [asdict(note) for note in self.inbox.notes()]
            return {"kinds": KINDS, "cards": self.knowledge.for_page(), "notes": notes}

    def add_file(self, name: str, content: bytes) -> Note:
        """Put the text of a file in the inbox."""
        return self.inbox.add(files.read_text(name, content), f"file {name}")

    def sort_note(self, note_id: str) -> None:
        """Let the AI propose where a note belongs."""
        ai = self._ai()
        note = self.inbox.get(note_id)
        filing = assistant.sort_note(ai, self.knowledge, note)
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
                title=change["title"],
                kind=change["kind"],
                body=change["body"],
                when=change["when"],
                private=card.private if card else False,
                card_id=card.id if card else "",
            )
            self._drop_proposal(note, position)

    def skip(self, note_id: str, position: int) -> None:
        """Leave out one proposed change."""
        with self.lock:
            note = self.inbox.get(note_id)
            self._proposal(note, position)
            self._drop_proposal(note, position)

    def interview(self) -> list[dict[str, str]]:
        """Questions that would make the knowledge base richer."""
        ai = self._ai()
        with self.lock:
            found = lines.read(self._load()[0])
        questions = assistant.interview(ai, self.knowledge, found)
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

    # --- Files and helpers --------------------------------------------------------------------

    def _ai(self) -> Claude:
        if self.ai is None:
            raise ValueError("add an API key to .env and start the studio again to use the AI")
        if self.costs.this_month()["dollars"] >= self.limit:
            raise ValueError(f"the AI reached your limit of ${self.limit:g} for this month")
        return self.ai

    def _add_cost(self, amount: float) -> None:
        with self.lock:
            self.costs.add(amount)

    @staticmethod
    def _beside(cv_path: Path, name: str) -> Path:
        """A file that belongs to a CV, such as `cv.studio.json`."""
        return cv_path.with_suffix(f".{name}.json")

    def _review(self) -> dict[str, Any]:
        """The last review of this CV."""
        path = self._beside(self.cv_path, "review")
        empty = {"impression": "", "requirements": []}
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty

    def _load(self, cv_path: Path | None = None) -> tuple[str, list[Entry]]:
        """The text and the options of a CV; of the open one if none is given."""
        cv_path = cv_path or self.cv_path
        markdown = cv_path.read_text(encoding="utf-8")
        saved = self._beside(cv_path, "studio")
        if saved.exists():
            return markdown, json.loads(saved.read_text(encoding="utf-8"))
        return markdown, self._first_version_options(cv_path)

    def _first_version_options(self, cv_path: Path) -> list[Entry]:
        """Options that were saved by the first editor, which kept only their text."""
        old = self._beside(cv_path, "options")
        entries = json.loads(old.read_text(encoding="utf-8")) if old.exists() else []
        found = []
        for entry in entries:
            options = [self._option(text) for text in entry["options"]]
            found.append(self._new_entry(entry["line"]) | {"options": options})
        return found

    def _write(self, markdown: str, entries: list[Entry]) -> None:
        self.cv_path.write_text(markdown, encoding="utf-8", newline="\n")
        _write_json(self._beside(self.cv_path, "studio"), entries)

    def _save(
        self, before: str, after: str, entries: list[Entry], old: str = "", new: str = ""
    ) -> None:
        """Write a change to the CV, remember it for undo, and show the result."""
        self.history.append((before, after, old, new))
        self._write(after, entries)
        self._rebuild()

    def _rebuild(self) -> None:
        """Make the PDF and the pages. When that fails, the last good pages stay."""
        try:
            self.pdf_path, rendered = build(self.cv_path)
            self.pages, self.warnings = rendered.pages, rendered.warnings
        except ValueError as error:
            self.warnings = [str(error)]
        self.version += 1

    @staticmethod
    def _new_entry(text: str) -> Entry:
        return {"line": text, "options": [], "asks": [], "tip": "", "unsure": []}

    def _entry(self, entries: list[Entry], text: str) -> Entry:
        for entry in entries:
            if entry["line"] == text:
                return entry
        entries.append(self._new_entry(text))
        return entries[-1]

    @staticmethod
    def _option(
        text: str, reason: str = "", guesses: list[str] | None = None, round_id=""
    ) -> dict[str, Any]:
        return {
            "id": secrets.token_hex(4),
            "text": text,
            "reason": reason,
            "guesses": list(guesses or []),
            "round": round_id,
        }

    @staticmethod
    def _texts(entry: Entry) -> set[str]:
        return {entry["line"], *(option["text"] for option in entry["options"])}
