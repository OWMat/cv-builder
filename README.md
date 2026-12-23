# CV Builder

[![CI](https://github.com/OWMat/cv-builder/actions/workflows/ci.yml/badge.svg)](https://github.com/OWMat/cv-builder/actions/workflows/ci.yml)

An AI CV builder that knows your whole career. It is an app on your own computer: no website, no account.

![One line of a CV is open, with three suggestions and a reason for each](docs/cv.svg)

*Jamie is made up. The suggestions are real answers from Claude.*

## Why

It is hard to write a CV when you have forgotten half of what you did. An AI can help, but if it knows nothing
about you, it writes sentences that could be about anyone.

So this app does two things: it keeps track of your work, and it uses that to help you write.

## What it does

### It remembers your work

Tell it what you did, whenever something happens. You can ramble, also into your phone. The AI understands "about
150 people, no wait 160", and shows what it wants to change. Nothing is saved until you accept it.

![A rambling note on the left, with the changes the AI proposes, and the cards on the right](docs/career.svg)

You can also add an old CV or a thesis, or let the AI ask you questions. Every card is a small text file that you
can edit yourself.

### It helps you write

Click a line to get new wording, with a reason for every option. The AI may guess to make a line stronger, but
**guesses are marked**, so you never claim something by accident. You always decide, and you can write anything
yourself.

### It compares your CV with a vacancy

Paste a vacancy, and you get a copy of your CV for that job. The AI says honestly how well you match, what is
missing, and what you forgot to mention.

![What the vacancy asks for, with a strong, partly or missing for each point](docs/vacancy.svg)

### You choose the AI

Use your own key for Claude, ChatGPT or Gemini, and pick a model per job. Let one write and another one review,
because a second model often sees what the writer misses. Most questions cost between a tenth of a cent and
5 cents, and the AI stops at a monthly limit that you set.

## Start

You need [git](https://git-scm.com) and [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/OWMat/cv-builder
cd cv-builder
uv run cv studio
```

The app opens with an example CV. Then:

1. Open **Settings** and paste your own API key. You pay that company for what you use, so set a limit there too.
   Without a key, everything works except the AI.
2. Open **My career** and add your old CV, or tell what you did.
3. On Windows, `uv run cv shortcut` puts an icon on your desktop.

If you have [Claude Code](https://claude.com/claude-code), the app can use that login instead of a key.

To add notes from your phone, start with `uv run cv studio --phone` and open the link it shows, on the same
Wi-Fi. Use the microphone on your phone's keyboard to talk.

## Privacy

- Everything about you stays in the folder `personal/`, and your keys in `.env`. Git ignores both.
- The company behind the model you choose gets your cards, your CV and the vacancy. It never gets your **private
  cards**, or the name and contact details at the top of your CV.
- Only your own computer can open the app. The phone page can add notes but not read anything, and needs a secret
  link. It has no encryption, so use it on Wi-Fi you trust.
- Do you publish your own copy? `git config core.hooksPath hooks` blocks commits and pushes with your personal
  data or API keys. List your name and employers in `personal/privacy.txt`, one per line.

## How it is built

Python, with FastAPI for the pages, [Typst](https://typst.app) for the PDF, and plain JavaScript.

| Where | What |
|---|---|
| [`studio.py`](src/cvbuilder/studio.py) | everything you can do in the app |
| [`assistant.py`](src/cvbuilder/assistant.py) | what the AI is asked, and how its guesses are marked |
| [`ai.py`](src/cvbuilder/ai.py), [`models.py`](src/cvbuilder/models.py) | which model does which job, and what it costs |
| [`knowledge.py`](src/cvbuilder/knowledge.py), [`inbox.py`](src/cvbuilder/inbox.py) | the cards, and the notes that still need a place |
| [`web.py`](src/cvbuilder/web.py), [`assets/`](src/cvbuilder/assets) | the pages |
| [`privacy.py`](src/cvbuilder/privacy.py) | searches for personal data and keys before a commit or push |

Some choices:

- **All cards go along with every question.** A career easily fits in what a model can read at once. A search for
  the "relevant" cards would add work, and could miss some.
- **The AI marks its own guesses, and code checks the numbers.** A model can forget to mark one.
- **No rule that every line needs a source.** The first version had that. The checks worked, but the text got
  worse, so now the app warns and you decide.

```sh
uv run pytest
uv run ruff check && uv run ruff format --check
```

## Use

You may use and change this for your own CV. For anything else, please ask.
