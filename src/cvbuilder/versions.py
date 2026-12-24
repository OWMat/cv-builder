"""Keeps the CVs that belong together in step: the general one, its translation, and the copies.

It only proposes. The user decides for every line whether it changes.
"""

import json
import shutil
from dataclasses import asdict
from pathlib import Path
from typing import TYPE_CHECKING, Any

from cvbuilder import assistant, lines
from cvbuilder.design import design_path
from cvbuilder.translation import Difference, find_differences, is_english
from cvbuilder.updates import Update, entry_of, find_updates

if TYPE_CHECKING:
    from cvbuilder.studio import Studio

TRANSLATION = "translation:"  # cannot be the name of a vacancy, because of the colon


class Versions:
    """Finds what changed in one CV and may have to change in another."""

    def __init__(self, studio: "Studio", personal: Path) -> None:
        self.studio = studio
        self.translated_cv = personal / "translation" / "cv.md"
        self.info_path = self.translated_cv.with_name("info.json")

    def state(self) -> dict[str, Any]:
        """What the page shows about the other versions of the open CV."""
        studio = self.studio
        updates = self._updates(studio.vacancy) if studio.vacancy else []
        waiting = [
            {
                "id": vacancy["id"],
                "title": vacancy["title"],
                "count": count,
                "fromHere": self._source(vacancy["id"]) == studio.cv_path,
            }
            for vacancy in studio.vacancies.all()
            if (count := len(self._updates(vacancy["id"])))
        ]
        return {
            "updates": [asdict(update) | {"id": update.id} for update in updates],
            "waiting": waiting,
            "translation": self._translation_state(),
        }

    # --- From the general CV to the copies for vacancies --------------------------------------

    def use_update(self, update_id: str) -> None:
        """Take over a line from the CV that the open one was copied from."""
        with self.studio.lock:
            self._use(self._update(update_id))

    def use_all_updates(self) -> None:
        """Take over every line that changed."""
        with self.studio.lock:
            for _ in self._updates(self.studio.vacancy):
                # A line can be the place for the next one, so look again after every change.
                if left := self._updates(self.studio.vacancy):
                    self._use(left[0])

    def skip_update(self, update_id: str) -> None:
        """Leave the open CV as it is, and do not ask again."""
        with self.studio.lock:
            path = self._skipped_path(self.studio.cv_path)
            skipped = [*_read(path, []), self._update(update_id).id]
            _write(path, skipped)

    def _use(self, update: Update) -> None:
        now = self._line(update.before or update.below)
        if update.before:
            self.studio.change(now.start, now.text, update.after, guesses=update.guesses)
        else:
            self.studio.add(now.start, now.text, update.kind, update.after, update.guesses)

    def _update(self, update_id: str) -> Update:
        vacancy = self.studio.vacancy
        found = (u for u in (self._updates(vacancy) if vacancy else []) if u.id == update_id)
        if update := next(found, None):
            return update
        raise ValueError("this change is not there any more")

    def _updates(self, vacancy: str) -> list[Update]:
        info = self.studio.vacancies.info(vacancy)
        if info.get("status", "writing") != "writing":
            return []  # it was sent, so it should stay what the employer has
        original, entries = self.studio.load(self._source(vacancy))
        copy_path = self.studio.vacancies.cv_path(vacancy)
        return find_updates(
            lines.read(original),
            entries,
            lines.read(copy_path.read_text(encoding="utf-8")),
            info.get("start"),
            _read(self._skipped_path(copy_path), []),
        )

    def _source(self, vacancy: str) -> Path:
        """The CV that a vacancy started from."""
        came_from = self.studio.vacancies.info(vacancy).get("from", "")
        is_translated = came_from == TRANSLATION and self.translated_cv.exists()
        return self.translated_cv if is_translated else self.studio.general_cv

    @staticmethod
    def _skipped_path(cv_path: Path) -> Path:
        return cv_path.with_suffix(".skipped.json")

    # --- The translation ----------------------------------------------------------------------

    def translate(self) -> None:
        """Make a version of the general CV in the other language."""
        studio = self.studio
        studio.ai.ready("write")
        with studio.lock:
            markdown, entries = studio.load(studio.general_cv)
        found = lines.read(markdown)
        first = assistant.header_size(found)
        language = self._other_language(found)
        texts = assistant.translate(studio.ai, language, [x.text for x in found[first:]])
        translated, pairs, new_entries = markdown, [], []
        for number, line in reversed(list(enumerate(found))):
            text = line.text if number < first else texts.get(number - first, "")
            entry = studio.new_entry(text or line.text)
            unsure = entry_of(entries, line.text).get("unsure", [])
            entry["unsure"] = [*unsure, *assistant.new_numbers(text, line.text)]
            if not text:
                entry["tip"] = "The AI skipped this line, so it is not translated yet."
            translated = lines.replace(translated, line.start, line.text, entry["line"])
            pairs.insert(0, (line.text, entry["line"]))
            new_entries.insert(0, entry)
        with studio.lock:
            self.translated_cv.parent.mkdir(exist_ok=True)
            if self.translated_cv.exists():
                shutil.copy(self.translated_cv, self.translated_cv.with_name("cv-before.md"))
            self.translated_cv.write_text(translated, encoding="utf-8", newline="\n")
            _write(self.translated_cv.with_suffix(".studio.json"), new_entries)
            self.translated_cv.with_suffix(".review.json").unlink(missing_ok=True)
            design, own_design = design_path(studio.general_cv), design_path(self.translated_cv)
            if design.exists() and not own_design.exists():
                shutil.copy(design, own_design)
            _write(self.info_path, {"language": language, "pairs": pairs, "ideas": {}})
            if not studio.vacancy:
                studio.open(TRANSLATION)

    def translate_changes(self) -> None:
        """Let the AI translate the lines that changed in the other version."""
        studio = self.studio
        studio.ai.ready("write")
        with studio.lock:
            info = self._info()
            texts = [d.other for d in self._differences() if self._idea(d, info) is None]
            here = [line.text for line in lines.read(studio.load()[0])]
            is_translated = studio.cv_path == self.translated_cv
        language = info["language"] if is_translated else _opposite(info["language"])
        reference = here[assistant.header_size(lines.read(studio.load()[0])) :]
        if not texts:
            return
        found = assistant.translate(studio.ai, language, texts, reference)
        with studio.lock:
            info = self._info()
            info["ideas"] |= {texts[number]: text for number, text in found.items()}
            _write(self.info_path, info)

    def use_difference(self, difference_id: str) -> None:
        """Let this version follow the other one, for one line."""
        with self.studio.lock:
            info, before = self._info(), self.info_path.read_text(encoding="utf-8")
            difference = self._difference(difference_id)
            text = self._idea(difference, info)
            if text is None:
                raise ValueError("this line is not translated yet")
            guesses = assistant.new_numbers(text, difference.other)
            if difference.here:
                now = self._line(difference.here)
                self.studio.change(now.start, now.text, text, guesses=guesses)
            else:
                name = next(x.text for x in lines.read(self.studio.load()[0]) if x.kind == "name")
                now = self._line(difference.below or name)
                self.studio.add(now.start, now.text, difference.line_kind, text, guesses)
            self._pair(info, difference, text)
            self.studio.undo_also(self.info_path, before)

    def keep_difference(self, difference_id: str) -> None:
        """This version is fine as it is, so stop pointing at the line."""
        with self.studio.lock:
            difference = self._difference(difference_id)
            self._pair(self._info(), difference, difference.here)

    def _translation_state(self) -> dict[str, Any]:
        is_open = self.studio.cv_path == self.translated_cv
        if not self.translated_cv.exists():
            markdown, _ = self.studio.load(self.studio.general_cv)
            target = self._other_language(lines.read(markdown))
            return {"exists": False, "language": target, "differences": []}
        info = self._info()
        differences = [] if self.studio.vacancy else self._differences()
        return {
            "exists": True,
            "open": is_open,
            "language": info["language"],
            "original": _opposite(info["language"]),
            "differences": [
                asdict(d) | {"id": d.id, "idea": self._idea(d, info)} for d in differences
            ],
        }

    def _differences(self) -> list[Difference]:
        """What to look at in the open version."""
        studio = self.studio
        is_translated = studio.cv_path == self.translated_cv
        other_path = studio.general_cv if is_translated else self.translated_cv
        other, other_entries = studio.load(other_path)
        here, here_entries = studio.load()
        pairs = [tuple(pair) for pair in self._info()["pairs"]]
        if not is_translated:
            pairs = [(there, here_text) for here_text, there in pairs]
        return find_differences(
            lines.read(other), other_entries, lines.read(here), here_entries, pairs
        )

    def _difference(self, difference_id: str) -> Difference:
        known = self.translated_cv.exists() and not self.studio.vacancy
        found = (d for d in (self._differences() if known else []) if d.id == difference_id)
        if difference := next(found, None):
            return difference
        raise ValueError("this change is not there any more")

    def _other_lines(self) -> list[lines.Line]:
        """The lines of the version that is not open."""
        is_translated = self.studio.cv_path == self.translated_cv
        path = self.studio.general_cv if is_translated else self.translated_cv
        return lines.read(path.read_text(encoding="utf-8"))

    def _idea(self, difference: Difference, info: dict[str, Any]) -> str | None:
        """What this version would say. Contact details are copied, so no AI sees them."""
        if difference.kind == "gone":
            return ""
        other = self._other_lines()
        header = {line.text for line in other[: assistant.header_size(other)]}
        return (
            difference.other if difference.other in header else info["ideas"].get(difference.other)
        )

    def _pair(self, info: dict[str, Any], difference: Difference, here: str) -> None:
        """Remember that these two lines say the same now."""
        flip = self.studio.cv_path != self.translated_cv
        old = difference.pair and list(reversed(difference.pair) if flip else difference.pair)
        if difference.pair and difference.pair[0] in {line.text for line in self._other_lines()}:
            old = None  # another line has the same text, such as a city, and still needs the pair
        new = [here, difference.other] if flip else [difference.other, here]
        kept = [list(pair) for pair in info["pairs"] if list(pair) != old]
        info["pairs"] = [*kept, new] if any(new) else kept
        info["ideas"].pop(difference.other, None)
        _write(self.info_path, info)

    def _info(self) -> dict[str, Any]:
        if not self.info_path.exists():
            raise ValueError("there is no translation yet")
        return json.loads(self.info_path.read_text(encoding="utf-8"))

    @staticmethod
    def _other_language(found: list[lines.Line]) -> str:
        return "Dutch" if is_english(found) else "English"

    def _line(self, text: str) -> lines.Line:
        """A line of the open CV."""
        found = (line for line in lines.read(self.studio.load()[0]) if line.text == text)
        if line := next(found, None):
            return line
        raise lines.ChangedElsewhere("this line was changed, so the page was refreshed")


def _opposite(language: str) -> str:
    return "Dutch" if language == "English" else "English"


def _read(path: Path, default: Any) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def _write(path: Path, content: object) -> None:
    text = json.dumps(content, ensure_ascii=False, indent=2) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")
