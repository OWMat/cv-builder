# cv-builder

**Goal:** an AI CV builder that knows someone's whole career, helps them put it into strong words, and
leaves every decision to them. For the owner and for friends who clone it.

- **Never a gate.** The user may write anything on the CV. The AI may guess, but marks its guesses. Warnings
  inform; they never block.
- **The AI proposes, the user decides.** Nothing changes in the CV or the cards without a click.
- **Private cards and contact details never go to an AI.** Tests guard this.
- **The user chooses the model per job** in Settings. Keys are only in `.env`, and the page never gets them back.
- `personal/`: the CV (`cv.md`), the cards (`knowledge/`), open notes (`inbox/`) and a CV per
  vacancy (`vacancies/`). Read a file again before
  changing it, since the user edits too.
- The studio is the place to work on the CV (`uv run cv studio`), not the chat. Keep it calm: the CV reads like a
  document, and buttons only appear at the line that is open.

**The one hard rule:** personal information and API keys never go to GitHub. `personal/` and `.env` are
ignored by git. The hooks in `hooks/` check every commit and push. Never bypass them.

Code: `uv run ruff check`, `uv run ruff format` and `uv run pytest` before a commit. Test data is fictional.
Not built yet: help with the first cards, such as filling them from an old CV in one go. The pictures in `docs/`
show a made-up person.
