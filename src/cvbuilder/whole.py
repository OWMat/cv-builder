"""Looks at the CV as a whole: how a stranger reads it, how it fits a job, and what can go.

A stranger is an AI that gets the CV and nothing else, because a recruiter has no cards to look at.
The rest are proposals per line, just like those for one job. They are kept in `<cv>.plan.json`, and
what the stranger saw in `<cv>.stranger.json`.
"""

import json
import secrets
from pathlib import Path
from typing import TYPE_CHECKING, Any

from cvbuilder import assistant, lines
from cvbuilder.checks import missing_words
from cvbuilder.vacancies import vacancy_text

if TYPE_CHECKING:
    from cvbuilder.studio import Studio

AIMS = ("improve", "fit", "cut")  # everything together, fit it to a vacancy, or make it one page


class Whole:
    """What the AI says about the open CV as a whole."""

    def __init__(self, studio: "Studio") -> None:
        self.studio = studio

    def state(self, found: list[lines.Line]) -> dict[str, Any]:
        """What can still be used, and the words of the vacancy that the CV does not have."""
        cv_path = self.studio.cv_path
        stranger = {"by": "", "who": "", "sticks": [], "doubts": []} | self._read(
            cv_path, "stranger"
        )
        here = {line.text for line in found}
        stranger["doubts"] = [d for d in stranger["doubts"] if d["line"] in here]
        plan = {"aim": "", "by": "", "proposals": []} | self._read(cv_path, "plan")
        plan["proposals"] = [p for p in plan["proposals"] if self._is_open(p, found)]
        return {"stranger": stranger, "plan": plan, "words": self._words(cv_path, found)}

    def _words(self, cv_path: Path, found: list[lines.Line]) -> list[dict[str, Any]]:
        vacancy = vacancy_text(cv_path)
        if not vacancy:
            return []
        cards = self.studio.knowledge.for_ai()
        words = missing_words(vacancy, "\n".join(line.text for line in found))
        unknown = missing_words(vacancy, cards)
        return [{"word": word, "known": word not in unknown} for word in words]

    def look(self) -> Path:
        """Let someone read the CV who knows nothing else about this person. Gives that CV."""
        studio = self.studio
        model = studio.ai.ready("review")
        with studio.lock:
            cv_path = studio.cv_path  # the user may open another CV while the AI is reading
            found = lines.read(studio.load()[0])
        seen = assistant.first_look(studio.ai, found, vacancy_text(cv_path))
        doubts = [
            {"line": text, "doubt": doubt.doubt}
            for doubt in seen.doubts
            if (text := studio.text_at(found, doubt.line))
        ]
        saved = {"by": model.label, "who": seen.who, "sticks": seen.sticks, "doubts": doubts}
        with studio.lock:
            self._write(cv_path, "stranger", saved)
        return cv_path

    def rework(self, aim: str) -> Path:
        """Let the AI propose what to change, add, move up or leave out. Gives that CV."""
        studio = self.studio
        if aim not in AIMS:
            raise ValueError("this does not exist")
        model = studio.ai.ready("write")
        with studio.lock:
            cv_path = studio.cv_path
            found = lines.read(studio.load()[0])
            too_much = sum(any(p.page > 0 for p in places) for _, places in studio.places)
            answers = studio.jobs.answers(cv_path)
            turned_down = studio.rejected.for_ai(cv_path)
        vacancy = vacancy_text(cv_path)
        if aim == "fit" and not vacancy:
            raise ValueError("open a vacancy first")
        ideas = assistant.rework(
            *(studio.ai, studio.knowledge, found, aim, vacancy, too_much, answers, turned_down)
        )
        proposals = []
        settled = set()  # lines that get another text or go away: one idea for each is enough
        for idea in ideas:
            text = studio.text_at(found, idea.line)
            needs_text = idea.kind in ("change", "new")
            is_heading = bool(text) and found[idea.line].kind in ("section", "entry", "role")
            if is_heading and idea.kind != "new":
                continue
            if studio.rejected.covers(cv_path, idea.kind, text, idea.text):
                continue
            if idea.kind in ("change", "drop"):
                if text in settled:
                    continue
                settled.add(text)
            if text and bool(idea.text) == needs_text and idea.text != text:
                about = {"id": secrets.token_hex(4), "kind": idea.kind, "line": text}
                more = idea.model_dump(include={"text", "reason", "guesses", "cards", "checked"})
                proposals.append(about | more)
        with studio.lock:
            self._write(cv_path, "plan", {"aim": aim, "by": model.label, "proposals": proposals})
        return cv_path

    def use(self, proposal_ids: list[str]) -> None:
        """Put proposals on the CV, as one change that one Undo takes back."""
        studio = self.studio
        with studio.lock:
            plan = self.state(lines.read(studio.load()[0]))["plan"]
            chosen = [p for p in plan["proposals"] if p["id"] in proposal_ids]
            if not chosen:
                raise ValueError("this idea is not there any more")
            with studio.one_change():
                # A line that goes away can be the one that a new line belongs below.
                for proposal in sorted(chosen, key=lambda p: p["kind"] == "drop"):
                    self._use(proposal)

    def _use(self, proposal: dict[str, Any]) -> None:
        studio, kind = self.studio, proposal["kind"]
        markdown, entries = studio.load()
        line = studio.line_now(markdown, entries, proposal["line"])
        if line is None:
            return
        if kind == "new":
            below = "text" if studio.is_text_below(markdown, line) else "bullet"
            studio.add(line.start, line.text, below, proposal["text"], proposal["guesses"])
        elif kind == "first":
            while lines.move(markdown, line.start, line.text, -1) != markdown:
                studio.move(line.start, line.text, -1)
                markdown, entries = studio.load()
                line = studio.line_now(markdown, entries, line.text)
        else:
            studio.change(line.start, line.text, proposal["text"], guesses=proposal["guesses"])

    def clear(self, cv_path: Path) -> None:
        """Put away the proposals that were not used. They may come back another time."""
        with self.studio.lock:
            self._write(cv_path, "plan", self._read(cv_path, "plan") | {"proposals": []})

    def skip(self, proposal_id: str) -> str:
        """Leave out a proposal, and remember that. Gives the id of the rejected idea."""
        with self.studio.lock:
            cv_path = self.studio.cv_path
            plan = self._read(cv_path, "plan")
            proposals = plan.get("proposals", [])
            skipped = next((p for p in proposals if p["id"] == proposal_id), None)
            if skipped is None:
                raise ValueError("this idea is not there any more")
            left = [p for p in proposals if p is not skipped]
            self._write(cv_path, "plan", plan | {"proposals": left})
            about = (skipped[name] for name in ("kind", "line", "text"))
            return self.studio.rejected.add(cv_path, *about)

    @staticmethod
    def _is_open(proposal: dict[str, Any], found: list[lines.Line]) -> bool:
        """A proposal is done when the line changed, or stands where it should be."""
        texts = [line.text for line in found]
        if proposal["kind"] == "new":
            return proposal["text"] not in texts
        if proposal["line"] not in texts:
            return False
        number = texts.index(proposal["line"])
        return proposal["kind"] != "first" or found[number - 1].kind == found[number].kind

    @staticmethod
    def _read(cv_path: Path, name: str) -> dict[str, Any]:
        path = cv_path.with_suffix(f".{name}.json")
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    @staticmethod
    def _write(cv_path: Path, name: str, content: dict[str, Any]) -> None:
        text = json.dumps(content, ensure_ascii=False, indent=2) + "\n"
        cv_path.with_suffix(f".{name}.json").write_text(text, encoding="utf-8", newline="\n")
