# CV Builder

[![CI](https://github.com/OWMat/cv-builder/actions/workflows/ci.yml/badge.svg)](https://github.com/OWMat/cv-builder/actions/workflows/ci.yml)

I hate updating my CV and keeping track of it, so I automated a part of it using AI.

The app runs on your own computer. You write down what you did at work, and the AI sorts your notes into cards, with
one card for each subject. You can read and change those cards yourself. When you work on your CV, the AI uses the
cards to suggest better wording and to point out things you left out. Sometimes it guesses. The app marks those
guesses, so you can check whether they are true. Nothing changes until you accept it.

You can upload an old CV to start with. You can also paste a vacancy, and then the app makes a copy of your CV for that
job. The AI compares the copy with the vacancy, and it can write a first version of a cover letter. There are five
templates, and you can change the colour and add a photo.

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

You can add notes from your phone if you start the app with `uv run cv studio --phone` and open the link that it shows.
Your phone has to be on the same Wi-Fi. The connection is not encrypted, so do not use this on a public network.

## What happens to your data

The app saves everything about you in the folder `personal/`, and it saves your API keys in the file `.env`. Git ignores
both of them.

When you use the AI, your cards, the text of your CV and the vacancy are sent to the company that makes the model. Your
photo, the cards that you mark as private, and the name and contact details at the top of your CV are not sent. The app
also removes your name, email address, phone number and LinkedIn page from notes and old CVs before it sends them. It
does not recognise a home address, so you have to remove that yourself.

If you want to publish your own copy of this project, run `git config core.hooksPath hooks` first. Git then checks every
commit for your personal data and API keys.

## How the code works

The app is written in Python and uses FastAPI. The pages use plain JavaScript, and [Typst](https://typst.app) makes the
PDF. The code is in `src/cvbuilder`. You can start reading in [`studio.py`](src/cvbuilder/studio.py), which handles
everything you do with your CV. The questions for the AI are in [`assistant.py`](src/cvbuilder/assistant.py).

The AI reads all your cards with every question, because they easily fit in one prompt. It has to say which parts of its
answer are guesses, but it sometimes forgets one. That is why the app also checks whether the numbers in an answer are in
your cards or your CV.

You can run the tests with `uv run pytest`.

## Licence

You may use this code and change it for your own CV. Please ask me first if you want to use it for something else. The
app comes with the font [Source Sans](https://github.com/adobe-fonts/source-sans), which has its own
[open licence](src/cvbuilder/assets/fonts/LICENSE.md).
