# cv-builder

An AI-assisted CV builder: I log what I did (at work, in projects, in courses), the log is
structured into a fact base, and one-page CVs in English or Dutch are built from it,
tailored per vacancy.

Work in progress: building and checking CVs works, tailoring per vacancy comes next.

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

## Usage

Try it with the fictional example:

```sh
uv run cv check examples/cvs/general.en.yaml         # is every claim backed by a fact?
uv run cv build examples/cvs/general.en.yaml --png   # PDF and image in examples/output/
```

`build` refuses to make a CV when a claim has no source, when a number, tool or skill does not
match the fact base, or when the result is not exactly one page. Whether the wording itself is
fair still needs a human eye.

In Claude Code, `/sharpen` helps turn facts into strong bullets, and the `cv-critic` agent reviews
a finished CV and proposes better text.

## Personal data

My real CV data lives in `personal/`, which git ignores. Only the code, the templates and a
fictional example CV belong in this repository. A pre-commit hook blocks commits that contain
names, contact details or employers from the personal fact base.
