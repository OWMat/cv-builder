"""Rewrites all lines of one job together, and asks for the facts that would make them stronger.

One line at a time, the AI cannot see that two lines say the same or that the best thing is missing.
Its proposals are kept in `<cv>.jobs.json`, by the heading of the job. The user decides per line.
"""

import json
import secrets
from pathlib import Path
from typing import TYPE_CHECKING, Any

from cvbuilder import assistant, lines
from cvbuilder.checks import bullets_below
from cvbuilder.inbox import Note
from cvbuilder.privacy import without_contact
from cvbuilder.vacancies import vacancy_text

if TYPE_CHECKING:
    from cvbuilder.studio import Studio

Job = dict[str, Any]
WHOLE = ""  # questions about the whole CV are kept like those of a job, without a heading


class Jobs:
    """The jobs, schools and projects on the open CV, with what the AI proposes for each."""

    def __init__(self, studio: "Studio") -> None:
        self.studio = studio

    def state(self, found: list[lines.Line]) -> list[Job]:
        """Every heading with bullets below it, and the proposals that can still be used."""
        saved, jobs = self._read(self.studio.cv_path), []
        for number, line in enumerate(found):
            bullets = bullets_below(found, number) if line.kind in ("entry", "role") else []
            if bullets:
                job = self._empty() | saved.get(line.text, {})
                here = {bullet.text for bullet in bullets}
                open_ones = [p for p in job["proposals"] if self._is_open(p, here)]
                jobs.append(job | {"start": line.start, "text": line.text, "proposals": open_ones})
        return jobs

    def rewrite(self, start: int, heading: str) -> None:
        """Let the AI look at all lines of a job at once."""
        studio = self.studio
        model = studio.ai.ready("write")
        with studio.lock:
            cv_path = studio.cv_path  # the user may open another CV while the AI is writing
            found = lines.read(studio.load()[0])
            number = self._number(found, start, heading)
            answers = self.answers(cv_path, heading)
            turned_down = studio.rejected.for_ai(cv_path)
        result = assistant.rewrite_job(
            studio.ai, studio.knowledge, found, number, answers, vacancy_text(cv_path), turned_down
        )
        bullets = {found.index(b): b.text for b in bullets_below(found, number)}
        proposals = []
        for idea in result.lines:
            # A new line can come below the heading itself; the others are about a bullet.
            place = bullets.get(idea.line, "")
            is_new = idea.kind == "new"
            if studio.rejected.covers(cv_path, idea.kind, place, idea.text):
                continue
            if (place or is_new) and (idea.text or idea.kind == "drop") and idea.text != place:
                about = {"kind": idea.kind, "line": place, "text": idea.text}
                more = idea.model_dump(include={"reason", "guesses", "cards", "checked"})
                proposals.append({"id": secrets.token_hex(4)} | about | more)
        asked = {answer["question"] for answer in answers}
        questions = [q.model_dump() for q in result.questions if q.question not in asked]
        with studio.lock:
            new = {"by": model.label, "proposals": proposals, "questions": questions}
            job = self._job(cv_path, heading) | new | {"fresh": False}
            self._write(cv_path, heading, job)

    def use(self, heading: str, proposal_ids: list[str]) -> None:
        """Put proposals on the CV. Together they are one change, so one Undo takes them back."""
        studio = self.studio
        with studio.lock:
            chosen = [p for p in self._open_job(heading)["proposals"] if p["id"] in proposal_ids]
            if not chosen:
                raise ValueError("this idea is not there any more")
            with studio.one_change():
                for proposal in chosen:
                    self._use(heading, proposal)

    def _use(self, heading: str, proposal: dict[str, Any]) -> None:
        markdown, entries = self.studio.load()
        found = lines.read(markdown)
        jobs = (bullets_below(found, n) for n, line in enumerate(found) if line.text == heading)
        bullets = next(filter(None, jobs), [])
        if not bullets:
            raise ValueError("this job has no lines any more")
        now = next((line for line in bullets if line.text == proposal["line"]), None)
        if proposal["kind"] == "new":
            # The line it belongs below can have its new wording by now.
            place = now or self._same_place(entries, bullets, proposal["line"]) or bullets[-1]
            self.studio.add(
                place.start, place.text, "bullet", proposal["text"], proposal["guesses"]
            )
        elif now:
            self.studio.change(now.start, now.text, proposal["text"], guesses=proposal["guesses"])

    def _same_place(
        self, entries: list[dict[str, Any]], bullets: list[lines.Line], text: str
    ) -> lines.Line | None:
        known = self.studio.wordings_of(entries, text)
        return next((line for line in bullets if line.text in known), None)

    def skip(self, heading: str, item: str) -> str:
        """Leave out a proposal, or a question that the user does not want to answer.

        Gives the id of the rejected idea, or nothing for a question.
        """
        cv_path, rejected = self.studio.cv_path, ""
        with self.studio.lock:
            job = self._job(cv_path, heading)
            if skipped := next((p for p in job["proposals"] if p["id"] == item), None):
                about = (skipped[name] for name in ("kind", "line", "text"))
                rejected = self.studio.rejected.add(cv_path, *about)
            job["proposals"] = [p for p in job["proposals"] if p["id"] != item]
            if item in {q["question"] for q in job["questions"]}:
                self._close_question(job, item, "")
            self._write(cv_path, heading, job)
        return rejected

    def answer(self, heading: str, question: str, answer: str) -> Note:
        """Keep an answer for the next rewrite. It also becomes a note, to go into the cards."""
        studio = self.studio
        if not answer.strip():
            raise ValueError("the answer is empty")
        with studio.lock:
            job = self._job(studio.cv_path, heading)
            self._close_question(job, question, without_contact(answer.strip(), studio.owner()))
            self._write(studio.cv_path, heading, job | {"fresh": True})
            about = heading.partition("||")[0].replace("*", "").strip()
            text = f"Question: {question}\nAnswer: {answer.strip()}"
            return studio.inbox.add(f"About: {about}\n{text}" if about else text, "interview")

    def answers(self, cv_path: Path, heading: str | None = None) -> list[dict[str, str]]:
        """What the user answered about this CV, or about one job and the CV as a whole."""
        saved = self._read(cv_path)
        wanted = saved if heading is None else dict.fromkeys([WHOLE, heading])
        return [answer for name in wanted for answer in saved.get(name, {}).get("answers", [])]

    def questions(self, cv_path: Path, heading: str) -> list[dict[str, str]]:
        """The questions about a job that are still open."""
        return self._job(cv_path, heading)["questions"]

    def set_questions(
        self, cv_path: Path, heading: str, questions: list[assistant.Question], by: str
    ) -> None:
        """Keep new questions, without the ones that were asked before."""
        job = self._job(cv_path, heading)
        asked = {answer["question"] for answer in self.answers(cv_path)}
        new = [q.model_dump() for q in questions if q.question not in asked]
        self._write(cv_path, heading, job | {"by": by, "questions": new})

    @staticmethod
    def _close_question(job: Job, question: str, answer: str) -> None:
        """Remember what was asked, also without an answer, so the AI does not ask it again."""
        job["questions"] = [q for q in job["questions"] if q["question"] != question]
        job["answers"] = [*job["answers"], {"question": question, "answer": answer}]

    # --- Helpers ------------------------------------------------------------------------------

    @staticmethod
    def _is_open(proposal: dict[str, Any], here: set[str]) -> bool:
        """A line that has another text by now needs no other wording any more."""
        if proposal["kind"] == "new":
            return proposal["text"] not in here
        return proposal["line"] in here

    @staticmethod
    def _number(found: list[lines.Line], start: int, heading: str) -> int:
        for number, line in enumerate(found):
            if line.start == start and line.text == heading and bullets_below(found, number):
                return number
        raise lines.ChangedElsewhere("this job was changed, so the page was refreshed")

    def _open_job(self, heading: str) -> Job:
        jobs = self.state(lines.read(self.studio.load()[0]))
        if job := next((job for job in jobs if job["text"] == heading), None):
            return job
        raise ValueError("this job is not on the CV any more")

    def _job(self, cv_path: Path, heading: str) -> Job:
        return self._empty() | self._read(cv_path).get(heading, {})

    @staticmethod
    def _empty() -> Job:
        """`fresh` means that there are answers that the AI has not used yet."""
        return {"by": "", "proposals": [], "questions": [], "answers": [], "fresh": False}

    @staticmethod
    def _read(cv_path: Path) -> dict[str, Job]:
        path = cv_path.with_suffix(".jobs.json")
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def _write(self, cv_path: Path, heading: str, job: Job) -> None:
        text = json.dumps(self._read(cv_path) | {heading: job}, ensure_ascii=False, indent=2)
        cv_path.with_suffix(".jobs.json").write_text(text + "\n", encoding="utf-8", newline="\n")
