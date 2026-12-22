# CV Builder

[![CI](https://github.com/OWMat/cv-builder/actions/workflows/ci.yml/badge.svg)](https://github.com/OWMat/cv-builder/actions/workflows/ci.yml)

Turns a log of what I did at work, in projects and in courses into one-page CVs, tailored per
vacancy. AI writes the text; plain Python code checks that it stays true.

<img src="docs/example-cv.png" alt="One-page example CV of a fictional data analyst" width="600">

*Built from the fictional data in [`examples/`](examples/).*

## Why

Language models write fluent CVs, but they also invent numbers, inflate claims and quietly change
text you were happy with. I wanted the fluency without those problems, so the two jobs are split:

| AI (Claude Code) | Python (`cv` command) |
|---|---|
| asks for missing facts | rejects claims without a source |
| picks the evidence for a vacancy | rejects numbers and tools that don't match the facts |
| writes the whole CV | rejects changes to lines I approved |
| reads the result as a critical recruiter | rejects a PDF that isn't one page of readable text |

## How it works

```mermaid
flowchart LR
    log[Work log] --> facts[Fact base]
    facts --> draft[CV draft]
    vacancy[Vacancy] --> draft
    draft --> check{Python checks}
    check -- fails --> draft
    check -- passes --> critic[Independent critic]
    critic --> choice[I choose, line by line]
    choice --> pdf[One-page PDF]
```

- **Every line cites its facts.** A CV is a YAML file whose lines point to IDs in the fact base. This
  is called *grounding*: tying generated text to a source you can check.
- **Approved lines are locked.** Once I approve a line, `cv check` and `cv build` fail if it changes.
- **The critic knows nothing.** It sees only the finished page and the vacancy, not the writing
  instructions, because a reviewer who shares the writer's rules also shares its blind spots.
- **Versions can be compared blind.** `cv compare --blind` saves two CVs as unnamed images, so
  I judge the text and not which one is new.

The checks have a limit: they catch a wrong number, not a sentence that exaggerates in words. That
judgement stays with me.

## Try it

Requires [uv](https://docs.astral.sh/uv/). PDFs are made with [Typst](https://typst.app), which is
installed along with the Python packages.

```sh
uv sync
uv run cv check examples/cvs/general.en.yaml
uv run cv build examples/cvs/general.en.yaml --png    # writes to examples/output/
```

Change `120 weekly users` to `500` in the example and the check refuses it:

```text
examples/cvs/general.en.yaml: 1 problem(s)
  harbour-medior-analyst: number 500 is not in its sources
```

| Command | What it does |
|---|---|
| `cv validate` | checks the fact base against its schema |
| `cv check` / `cv build` | checks a CV / also makes the PDF |
| `cv lines`, `cv approve`, `cv release` | shows, locks and unlocks lines |
| `cv compare` | shows old next to new, or two unnamed images with `--blind` |
| `cv privacy-check` | looks for personal data in staged files, or in all commits with `--history` |

## Use it for your own CV

1. Copy `examples/facts.yaml` to `personal/facts.yaml` and fill in your own facts.
2. Turn on the privacy hook: `git config core.hooksPath hooks`.
3. Open the folder in [Claude Code](https://claude.com/claude-code) and type `/cv`, with a vacancy if
   you have one. The instructions are in [`.claude/skills/cv/`](.claude/skills/cv/SKILL.md).

`personal/` is ignored by git. The hook also blocks commits that contain names, contact details or
employers from your own fact base.

## Development

```sh
uv run pytest
uv run ruff check && uv run ruff format --check
```

Built with Python 3.12, Pydantic, Typer and Typst, together with Claude Code.
