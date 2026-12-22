# cv-builder: instructions for the coding agent

An AI-assisted CV builder: the user logs what they did (at work, in projects, in courses),
that log is structured into a fact base, and one-page CVs in English or Dutch are built from
it, tailored per vacancy. See [README.md](README.md).

## Instruction files

Instructions live in `AGENTS.md` (read by Codex CLI, Copilot, Cursor and others). The
`CLAUDE.md` next to it contains only `@AGENTS.md`, which Claude Code follows as an import.
Edit only `AGENTS.md`.

## Starting a session

Read `personal/HANDOFF.md` first if it exists: current state, the user's decisions and next steps.
Update it at the end of a session.

## Design

Three layers of data, in `personal/` (real, gitignored) or `examples/` (fictional, public):

1. **Log** `log/<year>.md`: dated free-text notes. Notes after `<!-- synced -->` are new.
2. **Fact base** `facts.yaml`: everything the user has done, with stable IDs and numbers.
   The single source of truth, in English, with no length limit.
3. **CV spec** `cvs/*.yaml` or `applications/<folder>/cv.yaml`: one CV. It holds the
   language, section order, profile and chosen entries. Every bullet lists its `sources`
   (fact IDs). Names, dates, employers and schools are referenced from the fact base,
   never retyped.

Code lives in `src/cvbuilder/` (Python 3.12, uv, ruff, pytest). Rendering uses Typst
(`templates/`). The `cv` CLI (`uv run cv --help`) is deterministic. AI steps run as
Claude Code commands and agents in `.claude/` for now (`/sharpen` writes bullets, the
`cv-critic` agent reviews a CV); later they move to Python behind one
function in `llm.py`.

## CV content rules

- Never invent facts, numbers, tools or dates. If a metric is missing, ask the user.
- Every bullet in a CV spec cites the fact IDs it is based on. Run `uv run cv check` after
  writing one.
- One project is one bullet. Write bullets with the method in `.claude/commands/sharpen.md`:
  the user's wording is raw material to improve, not text to copy.
- Bullets: strong verb + impact, quantified where the facts allow, at most 2 lines.
  At most 4 bullets for the current role, 2–3 for older ones.
- A CV is exactly one page. Never go below a 10pt font or ~1.5cm margins: cut content
  instead, and when adding something, suggest what to cut.
- Dutch CVs: natural Dutch, not a literal translation; keep the English tech terms Dutch
  recruiters use (Python, SQL, dashboarding).
- No photo, date of birth or marital status unless the user asks.

## Working agreements

- **Personal data:** the user's real CV content lives in `personal/`, which git ignores.
  Never commit or publish it; the repository holds only code, templates and a fictional
  example CV. The pre-commit hook (`hooks/pre-commit`, enabled with
  `git config core.hooksPath hooks`) runs `cv privacy-check`; still check every staged diff
  yourself before a commit. Tests and CI use only `examples/`.
- **Secrets:** API keys live only in `.env` (gitignored). Never print them.
- **AI provider:** keep every call to a language model behind one small function, so the
  provider (Anthropic, OpenAI, a local model) can be swapped in one place.
- **Public repository:** this project is meant for the user's public GitHub; publish
  nothing without the user's explicit go-ahead. Ask before committing or adding dependencies.
