# cv-builder

**Goal:** the best possible CV: strong, true, and good enough to get the user invited.

**What we do:** the user logs what they did, the log becomes a fact base, and AI writes one-page CVs
from it, in general or for a vacancy. Python checks that every claim is backed by a fact. The user
reacts, and we improve until they are happy. Use the `/cv` skill for this.

## Where things are

- `personal/` (private): `log/<year>.md` with raw notes, `facts.yaml` with all facts, `cvs/` and
  `applications/` with CVs, `decisions.md` with the user's choices, `HANDOFF.md` with current status.
- `src/cvbuilder/`: the `cv` command (`uv run cv --help`).
- `.claude/`: the `/cv` skill and the `cv-critic` agent.

`CLAUDE.md` only imports this file; edit `AGENTS.md`.

## Limits

- Never invent facts, numbers, tools or dates.
- Approved lines change only when the user asks for it.
- A CV is one page of readable text.
- `personal/` never goes to GitHub, in any form. It has its own local git history without a remote:
  commit there after changes. Before a push, run `uv run cv privacy-check --history`.
- Before a commit: `uv run ruff check`, `uv run ruff format` and `uv run pytest`. Tests use the
  fictional data in `tests/data/`.
