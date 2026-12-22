# CV Builder

[![CI](https://github.com/OWMat/cv-builder/actions/workflows/ci.yml/badge.svg)](https://github.com/OWMat/cv-builder/actions/workflows/ci.yml)

AI writes a one-page CV from plain notes about what I did, and tailors it to a vacancy. Separate
checks keep it true, and keep my personal data off GitHub.

## Write freely, check afterwards

Language models write fluent CVs, but they also invent numbers and inflate claims. My first version
prevented that with rules: every line had to cite its sources, and approved lines were locked. The
checks worked, but the text did not get better: every rewrite reshuffled the same phrases.

This version separates the two jobs. The writer gets the facts and a goal, nothing else. Checking
happens afterwards, by others who never see how the text came about:

| Who | Sees | Question |
|---|---|---|
| Writer (AI) | the facts and the vacancy | What is the strongest true CV? |
| Fact-checker (AI) | the facts and the CV | Does every claim hold, including how strong it is? |
| Recruiter (AI) | only the finished page and the vacancy | Would I invite this person? |
| Python | the facts and the CV | Is every number in the facts? Is it one readable page? |
| Me | everything | Is this me? |

```mermaid
flowchart LR
    facts[facts.md] --> writer[Writer]
    vacancy[Vacancy] --> writer
    writer --> cv[cv.md]
    cv --> python[Python: numbers, one page]
    python --> pdf[PDF]
    cv --> checker[Fact-checker]
    pdf --> recruiter[Recruiter]
    checker -- problems --> writer
    recruiter -- doubts --> writer
```

Checking AI output with a second model that has its own, limited context is known as *LLM as a
judge*. It catches what code cannot, such as "helped" turning into "led". It can also be wrong, so it
advises and I decide.

## What it looks like

The CV is a Markdown file that I can edit myself. Text after `||` goes to the right of the page.

```markdown
### **Harbour Logistics** || Rotterdam

#### **Data Analyst** | *Power BI, SQL* || Mar 2025 – Present

- Built the central stock report with one colleague; 6 warehouses and 500 weekly users rely on it
```

`cv build` picks the largest font size that fits on one page. If a number is not in the facts, it says
so:

```text
$ uv run cv build
Built personal/Jamie de Vries - CV.pdf
Not in facts.md, so check before you send this CV:
  500 in: Built the central stock report with one colleague; 6 warehouses and 500 weekly users rely on it
```

## Privacy

Everything personal lives in `personal/`, which git ignores. As a second lock, git hooks search every
commit and every push for my name, contact details and employers. PDFs and images are always blocked,
because they can't be searched reliably. If the list of search terms is missing, the hook refuses
instead of letting everything through.

The AI steps run in Claude Code, so the notes do go to the AI provider.

## Use it for your own CV

You need [uv](https://docs.astral.sh/uv/) and [Claude Code](https://claude.com/claude-code).

1. Run `uv sync`, and turn on the privacy hooks with `git config core.hooksPath hooks`.
2. Write down what you did in `personal/facts.md`, in any form.
3. List your name and employers in `personal/privacy.txt`, one per line.
4. Open the folder in Claude Code and type `/cv`, with a vacancy if you have one.

## Code

| Where | What |
|---|---|
| [`.claude/`](.claude) | the instructions for the writer, the fact-checker and the recruiter |
| [`document.py`](src/cvbuilder/document.py), [`render.py`](src/cvbuilder/render.py) | Markdown to a one-page PDF, with [Typst](https://typst.app) |
| [`facts.py`](src/cvbuilder/facts.py) | the number check |
| [`privacy.py`](src/cvbuilder/privacy.py) | the search for personal data |

```sh
uv run pytest
uv run ruff check && uv run ruff format --check
```
