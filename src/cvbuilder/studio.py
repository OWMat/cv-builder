"""The studio: one CV that is being improved, next to the knowledge base.

The CV stays plain Markdown. Everything around it lives in files with the same name:

- `<cv>.studio.json`: options, requests and points to check, matched on the text of the line
- `<cv>.review.json`: the last review
- `<cv>.jobs.json`: better lines and questions per job
- `<cv>.stranger.json` and `<cv>.plan.json`: what the AI says about the whole CV
- `<cv>.improve.json`: how far the user is with "Improve my CV"
- `<cv>.rejected.json`: ideas that the AI should not bring back
- `<cv>.design.json`: the look
- `<cv>.built.json`: which text and look the PDF of a vacancy has
"""

import json
import secrets
import shutil
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from cvbuilder import assistant, backup, files, lines
from cvbuilder.ai import AI
from cvbuilder.build import PHOTO, build, build_letter, read_photo
from cvbuilder.career import Career
from cvbuilder.checks import check
from cvbuilder.costs import Costs
from cvbuilder.design import (
    FONTS,
    TEMPLATES,
    design_path,
    load_design,
    save_design,
    save_photo,
)
from cvbuilder.document import name_of, parse, to_text
from cvbuilder.improve import Improve
from cvbuilder.inbox import Note
from cvbuilder.jobs import Jobs
from cvbuilder.old_cv import contact_line, to_markdown
from cvbuilder.privacy import without_contact
from cvbuilder.rejected import Rejected
from cvbuilder.render import Place, Rendered, thumbnail
from cvbuilder.updates import short_id
from cvbuilder.vacancies import STATUSES, Vacancies, vacancy_text
from cvbuilder.versions import TRANSLATION, Versions
from cvbuilder.whole import Whole
from cvbuilder.word import to_word

Entry = dict[str, Any]
LETTER = "letter.md"
EXAMPLE = Path(__file__).parent / "assets" / "example.md"  # what a first start shows


def _write_json(path: Path, content: object) -> None:
    text = json.dumps(content, ensure_ascii=False, indent=2)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


@dataclass
class Step:
    """One change to the CV, with what is needed to take it back."""

    before: str
    after: str
    old: str
    new: str
    tip: str
    files: dict[Path, str] = field(default_factory=dict)  # other files, as they were
    group: str = ""  # steps with the same group are taken back together


class Studio:
    """Everything the page can do. AI requests run outside the lock, so the page keeps working."""

    def __init__(self, cv_path: Path, personal: Path, ai: AI | None = None) -> None:
        self.general_cv = self.cv_path = cv_path
        self.personal = personal
        self.vacancies = Vacancies(personal / "vacancies")
        self.vacancy = ""  # the id of the vacancy that is open, empty for the general CV
        self.photo_path = personal / PHOTO
        self.ai = ai or AI(Costs(personal / "ai-costs.json"))
        self.phone_link = ""  # empty while the page for the phone is off
        self.lock = threading.RLock()
        self.career = Career(personal, self.ai, self.lock)
        self.knowledge, self.inbox = self.career.knowledge, self.career.inbox
        self.versions = Versions(self, personal)
        self.jobs = Jobs(self)
        self.whole = Whole(self)
        self.improve = Improve(self)
        self.rejected = Rejected(personal)
        self.group = ""  # while several changes count as one
        self.histories: dict[Path, list[Step]] = {}  # what can be undone, per CV
        self.built = ""  # the text of the CV that the pages show
        self.pages: list[bytes] = []
        self.places: list[tuple[str, list[Place]]] = []  # where each line is on the pages
        self.pdf_path: Path | None = None
        self.letter: Rendered | None = None
        self.letter_path: Path | None = None
        self.version = 0
        self.warnings: list[str] = []
        self._rebuild()

    # --- The CV -------------------------------------------------------------------------------

    @property
    def history(self) -> list[Step]:
        """The changes to the open CV that can be taken back."""
        return self.histories.setdefault(self.cv_path, [])

    def forget_history(self, cv_path: Path) -> None:
        """Undo nothing in a CV that was replaced or put away, or in the files beside it."""
        self.histories.pop(cv_path, None)
        for step in (step for steps in self.histories.values() for step in steps):
            step.files = {p: text for p, text in step.files.items() if p.parent != cv_path.parent}

    def state(self) -> dict[str, Any]:
        """Everything the page shows about the CV."""
        with self.lock:
            markdown, entries = self.load()
            if markdown != self.built:  # changed in another program
                self._rebuild()
            found = []
            current = lines.read(markdown)
            header = assistant.header_size(current)
            remarks, places = check(current), list(self.places)
            for number, line in enumerate(current):
                entry = self._entry(entries, line.text)
                # After a CV that could not be built, the pages can still show an older text.
                match = next((n for n, (text, _) in enumerate(places) if text == line.text), None)
                found.append(
                    asdict(line)
                    | entry
                    | {
                        "contact": number < header,
                        "checks": remarks.get(number, []),
                        "places": [] if match is None else places.pop(match)[1],
                    }
                )
            texts = {line.text for line in current}
            review = self._review()
            review["additions"] = [a for a in review["additions"] if a["text"] not in texts]
            design = asdict(load_design(self.cv_path))
            return {
                "vacancy": self.vacancy,
                "open": TRANSLATION
                if self.cv_path == self.versions.translated_cv
                else self.vacancy,
                "vacancies": self.vacancies.all(),
                "statuses": STATUSES,
                "vacancyText": vacancy_text(self.cv_path) if self.vacancy else "",
                "letter": self._letter(),
                "preparation": self._preparation(),
                "versions": self.versions.state(),
                "jobs": self.jobs.state(current),
                "whole": self.whole.state(current),
                "improve": self.improve.state(),
                "rejected": self.rejected.all(self.cv_path),
                "lines": found,
                "warnings": self.warnings,
                "review": review,
                "design": design | {"hasPhoto": self.photo_path.exists()},
                "templates": TEMPLATES,
                "fonts": FONTS,
                "isExample": markdown == EXAMPLE.read_text(encoding="utf-8"),
                "pages": len(self.pages),
                "version": self.version,
                "canUndo": bool(self.history),
                "ai": self.ai.payment,
                "costs": self.ai.costs.this_month() | {"limit": self.ai.limit},
                "notes": len(self.inbox.notes()),
                "phone": self.phone_link,
                "lastBackup": backup.last(self.personal),
            }

    def owner(self) -> str:
        """The name at the top of the general CV, which is never sent to an AI."""
        blocks = parse(self.general_cv.read_text(encoding="utf-8"))
        return next((block.text for block in blocks if block.kind == "name"), "")

    def plain_text(self) -> str:
        """The open CV without styling, to paste in an application form."""
        with self.lock:
            return to_text(self.load()[0])

    def word(self) -> bytes:
        """The open CV as a Word file."""
        with self.lock:
            return to_word(parse(self.load()[0]), load_design(self.cv_path))

    def interview(self) -> list[dict[str, str]]:
        """Questions that would make the knowledge base richer."""
        with self.lock:
            found = lines.read(self.load()[0])
        return self.career.interview(found)

    def change(
        self,
        start: int,
        old: str,
        new: str,
        option_id: str = "",
        guesses: list[str] | None = None,
    ) -> None:
        """Use another wording: an option, or the user's own. The old one stays as an option."""
        new = lines.one_line(new)
        with self.lock:
            markdown, entries = self.load()
            changed = lines.replace(markdown, start, old, new)
            tip = ""
            if new and new != old:
                entry = self._entry(entries, old)
                tip = entry["tip"]
                known = {option["text"]: option for option in entry["options"]}
                if old not in known:
                    entry["options"].append(self._option(old, guesses=entry["unsure"]))
                chosen = next((o for o in entry["options"] if o["id"] == option_id), None)
                chosen = chosen or known.get(new)
                if chosen is None:
                    chosen = self._option(new, guesses=guesses)
                    entry["options"].append(chosen)
                entry |= {"line": new, "tip": "", "unsure": chosen["guesses"]}
            self._save(markdown, changed, entries, old, new, tip)

    def add(
        self, start: int, old: str, kind: str, text: str, guesses: list[str] | None = None
    ) -> None:
        """Add a line below another one."""
        with self.lock:
            markdown, entries = self.load()
            if guesses:
                self._entry(entries, lines.one_line(text))["unsure"] = list(guesses)
            self._save(markdown, lines.insert(markdown, start, old, kind, text), entries)

    def move(self, start: int, old: str, step: int) -> None:
        """Move a line up or down."""
        with self.lock:
            markdown, entries = self.load()
            self._save(markdown, lines.move(markdown, start, old, step), entries)

    def undo(self) -> None:
        """Take back the last change to the CV. Options that were added since then stay."""
        with self.lock:
            if not self.history:
                return
            group = self.history[-1].group
            self._undo_step()
            while group and self.history and self.history[-1].group == group:
                self._undo_step()
            self._rebuild()

    @contextmanager
    def one_change(self) -> Iterator[None]:
        """Make several changes that one undo takes back. The pages are made once, at the end."""
        with self.lock:
            self.group = secrets.token_hex(4)
            try:
                yield
            finally:
                self.group = ""
                self._rebuild()

    def _undo_step(self) -> None:
        step = self.history.pop()
        old, new = step.old, step.new
        markdown, entries = self.load()
        if markdown != step.after:
            self.history.clear()
            raise ValueError("the CV was changed somewhere else, so there is nothing to undo")
        if new and new != old:
            entry = self._entry(entries, new)
            options = {option["text"]: option for option in entry["options"]}
            unsure = options[old]["guesses"] if old in options else []
            entry |= {"line": old, "tip": step.tip, "unsure": unsure}
        for path, text in step.files.items():
            path.write_text(text, encoding="utf-8", newline="\n")
        self._write(step.before, entries)

    def undo_also(self, path: Path, text: str) -> None:
        """Let the undo of the last change put another file back too."""
        self.history[-1].files[path] = text

    def confirm(self, start: int, old: str, remember: bool) -> Note | None:
        """The user checked the guesses in a line. They can go to the inbox, to be remembered."""
        with self.lock:
            markdown, entries = self.load()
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
        """Work on the CV for a vacancy, on the translation, or without an id on the general CV."""
        with self.lock:
            is_translation = vacancy == TRANSLATION
            if is_translation and not self.versions.translated_cv.exists():
                raise ValueError("there is no translation yet")
            if is_translation:
                self.cv_path = self.versions.translated_cv
            else:
                self.cv_path = self.vacancies.cv_path(vacancy) if vacancy else self.general_cv
            self.vacancy = "" if is_translation else vacancy
            self.pages, self.places, self.pdf_path = [], [], None
            self._rebuild()

    def add_vacancy(self, title: str, text: str, version: str = "") -> None:
        """Save a vacancy and open the CV for it, which starts from the general or translated CV."""
        with self.lock:
            translated = version == TRANSLATION and self.versions.translated_cv.exists()
            source = self.versions.translated_cv if translated else self.general_cv
            name = self.vacancies.add(title, text, source, TRANSLATION if translated else "")
            self._copy_guesses(source, self.vacancies.cv_path(name))
            self.open(name)

    def _copy_guesses(self, source: Path, copy: Path) -> None:
        """What is not checked yet in a CV is not checked in its copy either."""
        markdown, entries = self.load(source)
        current = {line.text for line in lines.read(markdown)}
        unsure = [entry for entry in entries if entry["unsure"] and entry["line"] in current]
        marks = [self.new_entry(entry["line"]) | {"unsure": entry["unsure"]} for entry in unsure]
        _write_json(self._beside(copy, "studio"), marks)

    def set_status(self, vacancy: str, status: str) -> None:
        """Remember how far an application is. A CV that is sent keeps the photo it has now."""
        with self.lock:
            was_sent = self.vacancies.is_sent(vacancy)
            self.vacancies.set_status(vacancy, status)
            is_sent = self.vacancies.is_sent(vacancy)
            cv_path = self.vacancies.cv_path(vacancy)
            own_photo = cv_path.with_name(PHOTO)
            if not is_sent:
                own_photo.unlink(missing_ok=True)
            elif not was_sent and load_design(cv_path).photo and self.photo_path.exists():
                shutil.copy(self.photo_path, own_photo)
            if status not in ("writing", "closed") and not was_sent:
                self._keep_what_is_sent(cv_path)
                self.vacancies.remember_sent(vacancy)
            if vacancy == self.vacancy and was_sent != is_sent:
                self._rebuild()

    def _keep_what_is_sent(self, cv_path: Path) -> None:
        """Copy the PDFs that go to the employer, so you can always see what they have."""
        own_photo = cv_path.with_name(PHOTO)
        photo = own_photo if own_photo.exists() else self.photo_path
        made = {"cv": build(cv_path, photo, keep=True)[1]}
        if letter := self._letter_text(cv_path):
            made["letter"] = build_letter(cv_path, letter, keep=True)[1]
        for kind in ("cv", "letter"):
            path = self.vacancies.sent_path(cv_path, kind)
            path.unlink(missing_ok=True)
            if kind in made:
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(made[kind].pdf)

    def remove_vacancy(self, vacancy: str) -> str:
        """Put a vacancy away, with its CV and letter. Gives the name to put it back with."""
        with self.lock:
            cv_path = self.vacancies.cv_path(vacancy)
            if vacancy == self.vacancy:
                self.open("")
            self.forget_history(cv_path)
            return self.vacancies.remove(vacancy)

    # --- AI for the CV ------------------------------------------------------------------------

    def suggest(self, start: int, old: str, ask: str) -> None:
        """Get new options for a line."""
        model = self.ai.ready("write")
        with self.lock:
            cv_path = self.cv_path  # the user may open another CV while the AI is writing
            markdown, entries = self.load()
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
            turned_down = self.rejected.for_ai(cv_path)
        vacancy = vacancy_text(cv_path)
        options = assistant.suggest(
            self.ai, self.knowledge, found, line, asks, earlier, vacancy, turned_down
        )
        round_id = secrets.token_hex(4)
        with self.lock:
            _, entries = self.load(cv_path)
            # The line may have another wording by now; then the old one is among its options.
            entry = next((e for e in entries if old in self._texts(e)), None)
            entry = entry or self._entry(entries, old)
            known = self._texts(entry)
            added = [
                self._option(option.text, option.reason, option.guesses, round_id, model.label)
                | option.model_dump(include={"angle", "cards", "checked"})
                for option in options
                if option.text not in known
            ]
            entry["options"] += added
            _write_json(self._beside(cv_path, "studio"), entries)
        if not added:
            raise ValueError("the AI had no other wording")

    def review(self) -> None:
        """Let the AI read the whole CV, and put a tip at the lines that need one."""
        model = self.ai.ready("review")
        with self.lock:
            cv_path = self.cv_path
            found = lines.read(self.load()[0])
            turned_down = self.rejected.for_ai(cv_path)
        vacancy = vacancy_text(cv_path)
        result = assistant.review(self.ai, self.knowledge, found, vacancy, turned_down)
        with self.lock:
            markdown, entries = self.load(cv_path)
            current = {line.text for line in lines.read(markdown)}
            for entry in entries:
                entry["tip"] = ""
            for tip in result.tips:
                if 0 <= tip.line < len(found) and found[tip.line].text in current:
                    entry = self._entry(entries, found[tip.line].text)
                    entry["tip"] = f"{entry['tip']} {tip.tip}".strip()
            review = result.model_dump(exclude={"tips", "additions"}) | {"by": model.label}
            review["additions"] = [
                {
                    "id": secrets.token_hex(4),
                    **addition.model_dump(
                        include={"text", "reason", "guesses", "cards", "checked"}
                    ),
                    "below": found[addition.below].text,
                    "instead": self.text_at(found, addition.instead_of),
                }
                for addition in result.additions
                if addition.text
                and self.text_at(found, addition.below)
                and not self.rejected.covers(cv_path, "new", "", addition.text)
            ]
            _write_json(self._beside(cv_path, "review"), review)
            _write_json(self._beside(cv_path, "studio"), entries)

    @staticmethod
    def text_at(found: list[lines.Line], number: int) -> str:
        """The text of a line that the AI points at. It cannot point at the contact details."""
        known = assistant.header_size(found) <= number < len(found)
        return found[number].text if known else ""

    # --- New lines that the review proposes ----------------------------------------------------

    def use_addition(self, addition_id: str) -> None:
        """Put a proposed line on the CV, below its heading or in the place of a weaker line."""
        with self.lock:
            markdown, entries = self.load()
            addition = self._addition(addition_id)
            weaker = self.line_now(markdown, entries, addition["instead"])
            if weaker:
                self._entry(entries, weaker.text)["options"].append(
                    self._option(addition["text"], addition["reason"], addition["guesses"])
                )
                _write_json(self._beside(self.cv_path, "studio"), entries)
                self.change(weaker.start, weaker.text, addition["text"])
                return
            above = self.line_now(markdown, entries, addition["below"])
            if above is None:
                raise ValueError("the line that this one belongs below is gone")
            kind = "text" if self.is_text_below(markdown, above) else "bullet"
            self._entry(entries, addition["text"])["unsure"] = list(addition["guesses"])
            added = lines.insert(markdown, above.start, above.text, kind, addition["text"])
            self._save(markdown, added, entries)

    def skip_addition(self, addition_id: str) -> str:
        """Leave out a proposed line, and remember that. Gives the id of the rejected idea."""
        with self.lock:
            review, skipped = self._review(), self._addition(addition_id)
            review["additions"].remove(skipped)
            _write_json(self._beside(self.cv_path, "review"), review)
            kind = "change" if skipped["instead"] else "new"
            return self.rejected.add(self.cv_path, kind, skipped["instead"], skipped["text"])

    def _addition(self, addition_id: str) -> dict[str, Any]:
        found = (a for a in self._review()["additions"] if a["id"] == addition_id)
        if addition := next(found, None):
            return addition
        raise ValueError("this idea is not there any more")

    def line_now(self, markdown: str, entries: list[Entry], text: str) -> lines.Line | None:
        """A line that may have another wording since the review."""
        entry = next((e for e in entries if text and text in self._texts(e)), None)
        texts = [text, entry["line"]] if entry else [text]
        return next((line for line in lines.read(markdown) if line.text in texts), None)

    @staticmethod
    def is_text_below(markdown: str, above: lines.Line) -> bool:
        """Whether a section has plain text in it, such as a list of skills."""
        found = lines.read(markdown)
        below = found[found.index(above) + 1 :]
        return above.kind == "text" or (
            above.kind == "section" and bool(below) and below[0].kind == "text"
        )

    # --- The look -----------------------------------------------------------------------------

    def redesign(self, **choices: Any) -> None:
        """Choose another template, colour, letters or photo for the open CV."""
        with self.lock:
            save_design(self.cv_path, load_design(self.cv_path).change(**choices))
            self._rebuild(changed=True)

    def set_photo(self, content: bytes) -> None:
        """Keep a photo for all CVs, and put it on the open one."""
        with self.lock:
            save_photo(self.photo_path, content)
            if self._is_sent():
                save_photo(self.cv_path.with_name(PHOTO), content)
            self.redesign(photo=True)

    def remove_photo(self) -> None:
        """Throw the photo away."""
        with self.lock:
            self.photo_path.unlink(missing_ok=True)
            self._photo().unlink(missing_ok=True)
            self.redesign(photo=False)

    def _photo(self) -> Path:
        """The photo for the open CV. One that was sent has a copy of its own."""
        own = self.cv_path.with_name(PHOTO)
        return own if self.vacancy and own.exists() else self.photo_path

    def thumbnail(self, template: str) -> bytes:
        """What the open CV looks like in a template."""
        with self.lock:
            design = load_design(self.cv_path).change(template=template)
            blocks = parse(self.load()[0])
            photo = read_photo(self._photo())
        return thumbnail(blocks, design, photo)

    # --- The letter ---------------------------------------------------------------------------

    def write_letter(self, ask: str) -> None:
        """Let the AI write a letter for the open vacancy, or change the one that is there."""
        self.ai.ready("write")
        with self.lock:
            cv_path = self.cv_path
            vacancy = vacancy_text(cv_path)
            if not vacancy:
                raise ValueError("open a vacancy first: a letter is always for one job")
            markdown = self.load()[0]
            before = self._letter_text(cv_path)
            turned_down = self.rejected.for_ai(cv_path)
        name = name_of(parse(markdown))
        current = without_contact(before, name)
        found = lines.read(markdown)
        letter = assistant.write_letter(
            self.ai, self.knowledge, found, vacancy, current, ask, turned_down
        )
        text = f"{letter.text.replace('[name]', '').strip()}\n\n{name}\n"
        with self.lock:
            if self._letter_text(cv_path) != before:
                raise ValueError("you changed the letter while the AI was writing, so yours stays")
            _write_json(self._beside(cv_path, "letter"), {"guesses": letter.guesses})
            self._save_letter(cv_path, text)

    def save_letter(self, text: str) -> None:
        """Keep the letter as the user wrote it."""
        with self.lock:
            if not self.vacancy:
                raise ValueError("open a vacancy first: a letter is always for one job")
            self._save_letter(self.cv_path, text)

    def _save_letter(self, cv_path: Path, text: str) -> None:
        text = text.replace("\r\n", "\n").strip() + "\n"
        cv_path.with_name(LETTER).write_text(text, encoding="utf-8", newline="\n")
        if cv_path == self.cv_path:
            self._rebuild()

    @staticmethod
    def _letter_text(cv_path: Path) -> str:
        path = cv_path.with_name(LETTER)
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def _letter(self) -> dict[str, Any]:
        """The letter for the page, with the guesses that are still in it."""
        text = self._letter_text(self.cv_path)
        saved = self._beside(self.cv_path, "letter")
        guesses = json.loads(saved.read_text(encoding="utf-8"))["guesses"] if saved.exists() else []
        pages = len(self.letter.pages) if self.letter else 0
        return {"text": text, "pages": pages, "guesses": [g for g in guesses if g in text]}

    # --- The interview ------------------------------------------------------------------------

    def prepare(self) -> None:
        """Let the AI predict the questions in the interview for the open vacancy."""
        model = self.ai.ready("review")
        with self.lock:
            cv_path = self.cv_path
            found = lines.read(self.load()[0])
        vacancy = vacancy_text(cv_path)
        if not vacancy:
            raise ValueError("open a vacancy first: an interview is always for one job")
        questions = assistant.prepare(self.ai, self.knowledge, found, vacancy)
        saved = {"by": model.label, "questions": [q.model_dump() for q in questions]}
        with self.lock:
            _write_json(self._beside(cv_path, "interview"), saved)

    def practise(self, question: str, answer: str) -> None:
        """Let the AI react to an answer that the user would give in the interview."""
        self.ai.ready("review")
        if not answer.strip():
            raise ValueError("the answer is empty")
        with self.lock:
            cv_path = self.cv_path
            found = lines.read(self.load()[0])
            text = without_contact(answer.strip(), self.owner())
        vacancy = vacancy_text(cv_path)
        said = assistant.feedback(self.ai, self.knowledge, found, vacancy, question, text)
        path = self._beside(cv_path, "interview")
        with self.lock:
            saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            for asked in saved.get("questions", []):
                if asked["question"] == question:
                    asked["feedback"] = said.model_dump()
            _write_json(path, {"by": "", "questions": []} | saved)

    def _preparation(self) -> dict[str, Any]:
        path = self._beside(self.cv_path, "interview")
        empty = {"by": "", "questions": []}
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty

    # --- An old CV ----------------------------------------------------------------------------

    def import_cv(self, name: str, file_name: str, content: bytes) -> Note:
        """Replace the general CV by an old one. Its text also becomes a note, to fill the cards."""
        name = lines.one_line(name)
        if not name:
            raise ValueError("fill in your name as it is in the file, so it can be taken out")
        self.ai.ready("file")
        text = files.read_text(file_name, content)
        old = assistant.read_old_cv(self.ai, without_contact(text, name))
        if not old.lines:
            raise ValueError("no CV was found in this file")
        with self.lock:
            if self.cv_path != self.general_cv:
                self.open("")
            markdown, entries = self.load()
            backup = self.cv_path.with_name("cv-before-import.md")
            backup.write_text(markdown, encoding="utf-8", newline="\n")
            self._save(markdown, to_markdown(name, contact_line(text), old), entries)
            return self.inbox.add(text, f"file {file_name}")

    # --- The backup ---------------------------------------------------------------------------

    def back_up(self) -> bytes:
        """Everything in the folder `personal/`, as one zip file."""
        with self.lock:
            content = backup.make(self.personal)
            backup.remember(self.personal)
            return content

    def restore(self, content: bytes) -> None:
        """Put a backup back, and show the general CV from it."""
        with self.lock:
            backup.restore(self.personal, content)
            self.histories.clear()
            self.open("")

    # --- Files and helpers --------------------------------------------------------------------

    @staticmethod
    def _beside(cv_path: Path, name: str) -> Path:
        """A file that belongs to a CV, such as `cv.studio.json`."""
        return cv_path.with_suffix(f".{name}.json")

    def _review(self) -> dict[str, Any]:
        """The last review of this CV."""
        path = self._beside(self.cv_path, "review")
        empty = {"impression": "", "requirements": [], "additions": []}
        return empty | (json.loads(path.read_text(encoding="utf-8")) if path.exists() else {})

    def load(self, cv_path: Path | None = None) -> tuple[str, list[Entry]]:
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
            found.append(self.new_entry(entry["line"]) | {"options": options})
        return found

    def _write(self, markdown: str, entries: list[Entry]) -> None:
        self.cv_path.write_text(markdown, encoding="utf-8", newline="\n")
        _write_json(self._beside(self.cv_path, "studio"), entries)

    def _save(
        self,
        before: str,
        after: str,
        entries: list[Entry],
        old: str = "",
        new: str = "",
        tip: str = "",
    ) -> None:
        """Write a change to the CV, remember it for undo, and show the result."""
        self.history.append(Step(before, after, old, new, tip, group=self.group))
        self._write(after, entries)
        if not self.group:
            self._rebuild()

    def _is_sent(self) -> bool:
        return bool(self.vacancy) and self.vacancies.is_sent(self.vacancy)

    def _rebuild(self, changed: bool = False) -> None:
        """Make the PDF and the pages. When that fails, the last good pages stay.

        The PDF of a CV that was sent is only made again when the user changes that CV.
        """
        self.built = self.cv_path.read_text(encoding="utf-8")
        self.letter = self.letter_path = None
        letter = self._letter_text(self.cv_path) if self.vacancy else ""
        look = design_path(self.cv_path)
        design = look.read_text(encoding="utf-8") if look.exists() else ""
        content, saved = short_id(self.built, design, letter), self._beside(self.cv_path, "built")
        is_same = saved.exists() and json.loads(saved.read_text(encoding="utf-8")) == content
        keep = self._is_sent() and is_same and not changed
        try:
            self.pdf_path, rendered = build(self.cv_path, self._photo(), keep)
            self.pages, self.warnings = rendered.pages, rendered.warnings
            self.places = [
                (line.text, [place for place in rendered.places if place.line == number])
                for number, line in enumerate(lines.read(self.built))
            ]
            if letter:
                self.letter_path, self.letter = build_letter(self.cv_path, letter, keep)
                self.warnings = [*self.warnings, *self.letter.warnings]
            if self.vacancy:
                _write_json(saved, content)
        except ValueError as error:
            self.warnings = [str(error)]
        self.version += 1

    @staticmethod
    def new_entry(text: str) -> Entry:
        """What the studio remembers about a line."""
        return {"line": text, "options": [], "asks": [], "tip": "", "unsure": []}

    def _entry(self, entries: list[Entry], text: str) -> Entry:
        for entry in entries:
            if entry["line"] == text:
                return entry
        entries.append(self.new_entry(text))
        return entries[-1]

    @staticmethod
    def _option(
        text: str, reason: str = "", guesses: list[str] | None = None, round_id="", by=""
    ) -> dict[str, Any]:
        return {
            "id": secrets.token_hex(4),
            "text": text,
            "reason": reason,
            "guesses": list(guesses or []),
            "round": round_id,
            "by": by,
        }

    def wordings_of(self, entries: list[Entry], text: str) -> set[str]:
        """All wordings of the line that has, or had, this text."""
        entry = next((e for e in entries if text and text in self._texts(e)), None)
        return self._texts(entry) if entry else {text}

    @staticmethod
    def _texts(entry: Entry) -> set[str]:
        return {entry["line"], *(option["text"] for option in entry["options"])}
