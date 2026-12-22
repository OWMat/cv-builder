# CV Builder

[![CI](https://github.com/OWMat/cv-builder/actions/workflows/ci.yml/badge.svg)](https://github.com/OWMat/cv-builder/actions/workflows/ci.yml)

Turns a CV in Markdown into a one-page PDF, checks its numbers against my own notes, and keeps my
personal data off GitHub.

## Why

Keeping a CV up to date in Word means fighting the layout, and after a few versions for different
vacancies it is hard to say whether every number is still right. I wanted my CV to work like code:
plain text, checked automatically, and built with one command.

```mermaid
flowchart LR
    notes[facts.md<br>what I did] --> check
    cv[cv.md<br>the CV] --> check{Numbers match?}
    cv --> fit[Fit to one page] --> pdf[PDF]
    check -- no --> warn[Warning with the line]
```

## What it does

- **Fits one page.** It tries font sizes from large to small and keeps the largest that fits. If even the
  smallest is too long, it refuses.
- **Compares wordings.** `cv edit` opens a local page with the alternatives per line next to the real CV. Pick
  one or type your own, and the page changes right away.
- **Checks the numbers.** Every number on the CV has to appear in my notes, however it is written: 2,000,
  2.000 and 2000 are the same.
- **Stays readable for recruitment software.** The text is read back from the PDF and compared with the
  source.
- **Keeps personal data private.** Git hooks search every commit and push for my name, contact details and
  employers.

## What it looks like

The CV is a Markdown file. Text after `||` goes to the right of the page.

```markdown
### **Harbour Logistics** || Rotterdam

#### **Data Analyst** | *Power BI, SQL* || Mar 2025 – Present

- Built the central stock report with one colleague; 6 warehouses and 500 weekly users rely on it
```

If a number is not in the notes, the build says so:

```text
$ uv run cv build
Built personal/Jamie de Vries - CV.pdf
Not in facts.md, so check before you send this CV:
  500 in: Built the central stock report with one colleague; 6 warehouses and 500 weekly users rely on it
```

## Privacy

Everything personal lives in `personal/`, which git ignores. The hooks are a second lock. They also find a
name that is split over two lines or a phone number with other spacing, and they block PDFs and images,
because those can't be searched reliably. If the list of search terms is missing, the hook refuses
instead of letting everything through.

## Use it for your own CV

You need [uv](https://docs.astral.sh/uv/).

1. Run `uv sync`, and turn on the privacy hooks with `git config core.hooksPath hooks`.
2. Write down what you did in `personal/facts.md`, in any form.
3. List your name and employers in `personal/privacy.txt`, one per line.
4. Write your CV in `personal/cv.md`; [`tests/data/cv.md`](tests/data/cv.md) is a fictional example.
5. Run `uv run cv edit` to improve it in the browser, or `uv run cv build` to only make the PDF.

[`.claude/`](.claude) has optional [Claude Code](https://claude.com/claude-code) instructions for going
through the text, including a fact-checker and a recruiter as second readers. The button
"Ask for new options" in the editor leaves a request for it. With these, your notes and CV are sent to the
AI provider.

## Code

| Where | What |
|---|---|
| [`document.py`](src/cvbuilder/document.py) | reads the Markdown |
| [`render.py`](src/cvbuilder/render.py), [`cv.typ`](templates/cv.typ) | make the one-page PDF, with [Typst](https://typst.app) |
| [`editor.py`](src/cvbuilder/editor.py), [`editor.html`](templates/editor.html) | the local editor, without extra packages |
| [`facts.py`](src/cvbuilder/facts.py) | checks the numbers |
| [`privacy.py`](src/cvbuilder/privacy.py) | searches for personal data |

```sh
uv run pytest
uv run ruff check && uv run ruff format --check
```
