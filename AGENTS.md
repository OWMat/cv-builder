# cv-builder

This app helps people keep track of their work and write their CV with AI. The owner uses it, and so do
friends who clone it.

- **Never a gate.** The user may write anything on the CV. The AI may guess, but marks its guesses. Warnings
  inform; they never block.
- **The AI proposes, the user decides.** Nothing changes in the CV or the cards without a click.
- **Private cards, contact details and the photo never go to an AI.** Text from outside, such as an old CV, goes
  through `privacy.without_contact` first. Tests guard this.
- **The user chooses the model per job** in Settings. Keys are only in `.env`, and the page never gets them back.
- `personal/`: the CV (`cv.md`), the cards (`knowledge/`), open notes (`inbox/`), the CV in the other
  language (`translation/`), and a CV and letter per vacancy (`vacancies/`). Read a file again before
  changing it, since the user edits too.
- The studio is the place to work on the CV (`uv run cv studio`), not the chat. Keep it calm: the page shows the real
  CV, a line opens in the panel next to it when you click it, and buttons are only in that panel.
- The app has a menu at the top, a list of the CVs on the left, and white panels that float on a soft blue-grey. Blue is
  only for the main button and for what is chosen or needs attention, so it does not compete with the colour of the
  CV. New functions go in a row that opens (`group` in `core.js`), not in a longer page.
- A CV for a vacancy that was sent never changes by itself, and gets no more proposals from the general CV.
- The reader under "What a stranger sees" never gets the cards. A recruiter does not have them either.
- "Improve your CV" is the main path: questions, one list of proposals, a stranger. A new kind of advice goes into that
  list, not behind a new button.
- An idea that the user skipped does not come back. Every question that proposes text gets `rejected.for_ai`, and the
  answers go through `rejected.covers`. New text also goes through `_finish` in `assistant.py`, which keeps the
  sources and lets a second model look for claims without one.
- After a change to a question for the AI, run `uv run python -m evals`. It costs about 70 requests, so ask first.
  `--cases` runs only some of them.
- A template is one Typst file in `assets/templates/`. Wrap every line in `spot`, so it can be clicked, and change no text:
  recruitment software has to find it in the PDF.

**The one hard rule:** personal information and API keys never go to GitHub. `personal/` and `.env` are
ignored by git. The hooks in `hooks/` check every commit and push. Never bypass them.

Code: `uv run ruff check`, `uv run ruff format` and `uv run pytest` before a commit. Test data is fictional.
The README is written in plain, whole sentences. It has no slogans, no example CV and no made-up people.
