# cv-builder: instructions for the coding agent

Turns a log of what the user did into one-page CVs in English or Dutch, tailored per vacancy, in
which every claim is backed by a fact. [README.md](README.md) explains the design.

`CLAUDE.md` only imports this file; edit `AGENTS.md`.

## Where things are

- `personal/` (real data, gitignored) and `examples/` (fictional, public) have the same layout:
  - `log/<year>.md`: dated raw notes. Those below `<!-- synced -->` are not in the fact base yet.
  - `facts.yaml`: everything the user has done, in English, with stable IDs. The only source for CVs.
  - `cvs/*.yaml`, `applications/<folder>/cv.yaml`: one CV each. Every line cites fact IDs.
- `personal/decisions.md`: the user's lasting choices about their CV. `personal/HANDOFF.md`: current
  status and next step. Read both before CV work; update them when something changes.
- `src/cvbuilder/`: the `cv` command (`uv run cv --help`), deterministic code without AI.
- `.claude/skills/cv/`: how to write a CV. `.claude/agents/cv-critic.md`: the independent reader.

Use the `/cv` skill for any CV text, however small the change.

## Rules without exceptions

- Never invent a fact, number, tool or date. If something is missing, ask.
- Approved lines change only when the user asks for it.
- Nothing from `personal/` leaves that folder: not in code, tests, examples, commit messages or on
  GitHub. The pre-commit hook helps, but check each staged diff yourself. Before a push, run
  `uv run cv privacy-check --history`.
- A CV is exactly one page, at least 10pt, with margins of about 1.5cm. Cut content, not size.
- No photo, date of birth or marital status unless the user asks.

## Code

Python 3.12, uv, ruff, pytest. Before a commit: `uv run ruff check`, `uv run ruff format`,
`uv run pytest`. Tests use only `examples/`. `personal/` is its own local git repository, without a
remote: commit there before and after changing the CV or the facts. Never add a remote to it.
