# CV Builder

[![CI](https://github.com/OWMat/cv-builder/actions/workflows/ci.yml/badge.svg)](https://github.com/OWMat/cv-builder/actions/workflows/ci.yml)

I hate updating my CV and keeping track of it, so I automated a part of it using AI.

The app runs on your own computer. You write down what you did at work, and the AI sorts your notes into cards, with one
card for each subject. You can read and change those cards yourself. When you work on your CV, the AI uses the cards to
suggest better wording and to point out things you left out. It first asks you for facts that would make your CV
stronger, and then it gives you one list of proposals. For each proposal you can see which card it comes from. Sometimes
the AI guesses. The app marks those guesses, and a second model looks for guesses that the first one did not mention, so
you can check whether they are true. Nothing changes until you accept it. When you skip a proposal, the app remembers
that, and you can say that it is not true or not your style.

You can also let the AI read your CV without your cards, because a recruiter does not have those either. It then says
who it thinks you are and which lines it doubts. When your CV is longer than one page, it can propose what to leave out.

You can upload an old CV to start with. You can also paste a vacancy, and then the app makes a copy of your CV for that
job. The AI compares the copy with the vacancy, proposes what to change for that job, and can write a first version of a
cover letter. The app also shows which words from the vacancy are not on your CV, which needs no AI. The AI can give you
the questions that you are likely to get in the interview, and it reacts to your answers when you practise. For every
vacancy you can write down what to do next and when. When you mark a CV as sent, the app keeps a copy of what you sent.
If you change your general CV later, the app shows which lines you can change in the other copies too.

The AI can translate your CV from English to Dutch or the other way around. When you change a line in one language, the
app shows you which line to change in the other one. There are nine templates, and you can change the colour and add a
photo. You can save your CV as a PDF or as a Word file. The app can be light or dark, which you choose in Settings.

## How to start the app

You need to install [git](https://git-scm.com) and [uv](https://docs.astral.sh/uv/) first. Then run these commands:

```sh
git clone https://github.com/OWMat/cv-builder
cd cv-builder
uv run cv studio
```

On Windows, you can run `uv run cv shortcut` to add the app to your desktop and Start menu.

You need an API key from Claude, ChatGPT or Gemini to use the AI. You can paste it on the Settings page. You pay that
company for every question, which usually costs a few cents or less. The app stops asking questions when it reaches the
monthly limit that you set. If you have [Claude Code](https://claude.com/claude-code), the app can use that instead of a
key. You can still write your CV and save it as a PDF without any AI.

You can also add notes by talking. Your browser turns your speech into text on your own computer if it can do that for
your language. If it cannot, it sends your voice to the company that makes the browser, and the app tells you that before
you start.

If you want to add notes from your phone, click on "Use my phone" on the Career page and scan the code. Your phone has to
be on the same Wi-Fi. The connection is not encrypted, so do not use this on a public network.

## What happens to your data

The app saves everything about you in the folder `personal/`, and it saves your API keys in the file `.env`. Git ignores
both of them. This also means that you do not have a copy anywhere else, so it is a good idea to save a backup now and
then. You can do that on the Settings page. Text that you typed but did not save yet is kept by your browser, also on
your own computer.

When you use the AI, your cards, the text of your CV and the vacancy are sent to the company that makes the model. Your
photo, the cards that you mark as private, and the name and contact details at the top of your CV are not sent. The app
also removes your name, email address, phone number and LinkedIn page from notes and old CVs before it sends them. It
does not recognise a home address, so you have to remove that yourself.

## How the code works

The app is written in Python and uses FastAPI. The pages use plain JavaScript, and [Typst](https://typst.app) makes the
PDF. The code is in `src/cvbuilder`. You can start reading in [`studio.py`](src/cvbuilder/studio.py), which handles
everything you do with your CV. The questions for the AI are in [`assistant.py`](src/cvbuilder/assistant.py).

The AI reads all your cards with every question, because they easily fit in one prompt. It has to say which parts of its
answer are guesses, but it sometimes forgets one. That is why the app also checks whether the numbers in an answer are in
your cards or your CV.

You can run the tests with `uv run pytest`.

## How I check if the advice is good

The tests check the code, but they do not say if a CV gets better. For that there is a small exam in `evals/`. It has
twelve short CVs. Six of them have two lines that say the same and a strong fact that is only in the cards. The app
improves the CV. Then the code counts whether it found that fact and joined those two lines. The other six are traps.
Some have cards that contradict each other or facts that are easy to exaggerate. One CV is already good, so the app
should leave it alone, and one person has turned down an idea that should not come back. Another AI model looks for
claims that are not in the cards and not marked as a guess. It also chooses between the old and the new text, without
knowing which is which and in both orders.

The first time, on 26 December 2026, the exam only had the first six cases. Claude Opus 5.6 passed every check, and
Claude Sonnet 5.6 preferred the new text every time. That mostly told me that the exam was too easy, so I added the
traps. Both models also come from the same company. No person has checked the choices of the second model yet either. I
also had to correct one check after that run, because it counted a good answer as wrong.

`uv run python -m evals` runs the exam, which takes about 70 AI requests. With `uv run python -m evals --judge` you
choose between the texts yourself, and then it shows how often you and the second model agree.
