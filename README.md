# cv-builder

An AI-assisted CV builder: I log what I did (at work, in projects, in courses), the log is
structured into a fact base, and one-page CVs in English or Dutch are built from it,
tailored per vacancy.

Work in progress. Example output and full usage follow once rendering is in place.

## How it works

1. **Log**: quick, dated free-text notes (`log/2026.md`).
2. **Fact base**: everything I've done, structured, with stable IDs and numbers (`facts.yaml`).
3. **CV spec**: one CV, selected from the fact base. Every bullet cites the facts it is based
   on, so a check can flag claims that aren't backed by a fact.

PDFs are rendered with [Typst](https://typst.app), so no LaTeX install is needed.

## Setup

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync                              # create the environment
git config core.hooksPath hooks      # enable the privacy pre-commit hook
uv run pytest                        # run the tests
uv run cv --help
```

## Personal data

My real CV data lives in `personal/`, which git ignores. Only the code, the templates and a
fictional example CV belong in this repository. A pre-commit hook blocks commits that contain
names, contact details or employers from the personal fact base.
