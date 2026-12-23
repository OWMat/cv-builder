# CV Builder

[![CI](https://github.com/OWMat/cv-builder/actions/workflows/ci.yml/badge.svg)](https://github.com/OWMat/cv-builder/actions/workflows/ci.yml)

An AI CV builder that knows your whole career. It runs on your own computer, in its own window. There is no
website and no account.

## Why

When I had to update my CV, I had forgotten half of what I had done. And when I asked an AI for help, it wrote
sentences that could be about anyone, because it knew nothing about me.

So I built a place to keep track of my work, and an editor that uses it.

## How it works

1. **Tell it what you did**, whenever something happens. Type it, or talk into your phone.
2. **The AI files it** in your knowledge base, after you approve.
3. **Open your CV** and ask for better wording. The AI knows your work, so its suggestions are about you.
4. **Choose what you like**, and download the PDF.

## What it does

**Knowledge base**

- **Ramble, and the AI files it.** It understands "about 150 people, no wait, 160", proposes changes to your
  cards and shows exactly what changes. Nothing is saved until you accept it.
- **Asks good questions** about what is missing, such as what got faster because of your work.
- **Reads files**, such as an old CV or a thesis (PDF, Word or text).
- **Stays yours.** Every card is a small Markdown file that you can edit anywhere.

**Studio**

- **Suggestions with a reason**, per line, next to the real page. Say what should change, or just ask.
- **Bold, but honest.** The AI may guess to make a line stronger, but marks what your knowledge base does not
  say. Plain code also marks new numbers, because a model can forget to.
- **A review** of the whole CV, as a recruiter would read it, with tips at the lines that need them.
- **A CV per vacancy.** Paste a vacancy, and you get a copy of your CV to work on. The AI compares it with what
  the employer asks for, and says honestly what is strong, what is missing, and what you left out.
- **One page** when it fits, in a PDF that recruitment software can read.
- **Your choice of AI.** Pick a model from Claude, ChatGPT or Gemini per job. Let one write and another one review,
  because a second model often sees what the writer misses.
- **Low costs, with a limit.** Most questions cost between a tenth of a cent and 5 cents. The page shows what you
  spent, and the AI stops at $10 a month, or at another limit that you set.

## An example

You say, on your phone:

> so eh yesterday we uhm rolled the stock report out to two more warehouses so its 8 now not 6, and I think
> about 150 people use it weekly, no wait 160

The AI proposes a change to the card "Central stock report":

```diff
- 120 weekly users, 6 warehouses.
+ About 160 weekly users, 8 warehouses.
+ Rolled out to two more warehouses on 22 December 2026 (from 6 to 8).
```

And for the line *"Built the central stock report with one colleague"*, the studio suggests:

> Replaced separate Excel files in 6 warehouses with one stock report, built with a colleague, for 120 weekly
> users
>
> *Shows what changed and at what scale, but leaves out your work on the shared definition.*

## Start

You need [uv](https://docs.astral.sh/uv/).

1. Run `uv sync`.
2. Make a folder `personal`, and copy [`tests/data/cv.md`](tests/data/cv.md) to `personal/cv.md` as a start.
3. Run `uv run cv studio`. Close the window to stop.
4. Open **Settings** and paste your own API key from Claude, ChatGPT or Gemini. You pay that company for what you
   use, so set a monthly limit there too. Without a key, everything works except the AI.
5. On Windows, `uv run cv shortcut` puts an icon on your desktop, so you don't need the terminal again.

No API key, but you do have [Claude Code](https://claude.com/claude-code)? Then the studio uses that login. It is
a bit slower, and counts towards the limits of your plan.

To add notes from your phone, run `uv run cv studio --phone` and open the link it shows, on the same Wi-Fi.
Use the microphone on your phone's keyboard to talk.

## Privacy

- Everything about you lives in `personal/`, which git ignores.
- The company behind the model you choose gets your cards, your CV without your name and contact details, the vacancy, and the note or line you
  ask about.
  **Private cards are never sent.**
- Only your own computer can open the studio. The phone page can add notes but can't read anything, and its
  link has a secret key. It has no encryption, so use it on Wi-Fi you trust.
- If you publish your copy: `git config core.hooksPath hooks` turns on a check that blocks commits and pushes
  with your personal data or API keys. List your name and employers in `personal/privacy.txt`, one per line.

## Code

| Where | What |
|---|---|
| [`studio.py`](src/cvbuilder/studio.py) | everything you can do: the CV, the suggestions and the notes |
| [`assistant.py`](src/cvbuilder/assistant.py) | what the AI is asked, and marking its guesses |
| [`ai.py`](src/cvbuilder/ai.py), [`models.py`](src/cvbuilder/models.py) | which model does which job, and what it costs |
| [`claude.py`](src/cvbuilder/claude.py), [`others.py`](src/cvbuilder/others.py), [`claude_code.py`](src/cvbuilder/claude_code.py) | the questions to Claude, ChatGPT and Gemini, and to Claude through Claude Code |
| [`vacancies.py`](src/cvbuilder/vacancies.py) | a CV per vacancy |
| [`knowledge.py`](src/cvbuilder/knowledge.py), [`inbox.py`](src/cvbuilder/inbox.py) | the cards, and the notes that still need a place |
| [`document.py`](src/cvbuilder/document.py), [`lines.py`](src/cvbuilder/lines.py) | read the Markdown, and change one line of it |
| [`render.py`](src/cvbuilder/render.py) | the PDF, with [Typst](https://typst.app) |
| [`web.py`](src/cvbuilder/web.py), [`phone.py`](src/cvbuilder/phone.py), [`assets/`](src/cvbuilder/assets) | the pages, without a JavaScript framework |
| [`desktop.py`](src/cvbuilder/desktop.py) | the window and the icon on the desktop |
| [`privacy.py`](src/cvbuilder/privacy.py) | searches for personal data and keys |

The cards go to the AI in full with every question. A career fits easily in what a model can read at once, so
there is no need for a vector database, which would search for the "relevant" parts and could miss some.

The first version was much stricter: every line had to cite its source. The checks worked, but the text got
worse, so I rebuilt it around the person who decides.

```sh
uv run pytest
uv run ruff check && uv run ruff format --check
```

## Use

You may use and change this for your own CV. For anything else, please ask.
