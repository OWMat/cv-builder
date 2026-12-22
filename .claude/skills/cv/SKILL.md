---
name: cv
description: Write, improve or tailor a one-page CV from the fact base. Use when the user wants a new CV, better CV text, or a CV for a specific vacancy.
argument-hint: "[path to a CV spec, or a vacancy (text, file or link)]"
---

Make the best true CV for: $ARGUMENTS

Success: a recruiter sees within ten seconds which job this person fits, a hiring manager wants
to ask about the work, and the user recognises themselves in every line.

## 1. Read

`personal/facts.yaml` with its `notes`, `personal/decisions.md` (the user's choices win over
everything below), the current CV spec if there is one, and [examples.md](examples.md). Run
`uv run cv lines <spec>` to see which lines are approved.

For a vacancy, save it as `personal/applications/<company-role>/vacancy.md` and write the CV as
`cv.yaml` in that folder. If a link cannot be opened, ask for the text.

## Two ways of working

- **Line by line:** the default for improving an existing CV. Follow the next section.
- **Whole CV:** for a new CV or a vacancy. Follow steps 2 to 6.

## Line by line

Go through the CV from top to bottom, one line per message:

1. Show the current line and say in a sentence or two what works and what holds it back.
2. Give 2 or 3 options that differ in angle, not only in wording. Say what each one does for a
   reader, and which you would pick. Keeping the current line is always an option.
3. If one missing fact would clearly lift the line, ask that single question, with an example answer.
4. When the user chooses or mixes options, put the line in the spec, run `cv check`, approve it with
   `cv approve`, save any new fact in the log and `facts.yaml`, and go on to the next line.

Do not touch other lines along the way. At the end, build the PDF, look at the page as a whole and
run the critic once.

## 2. Close the gaps, once

Know the target role before writing. Then look for what would lift the CV most: a result behind a
strong project, its scale, what changed because of it. Ask everything in one message, at most 8
questions, most valuable first, each with an example of a useful answer. "I don't know" is fine; a
reasonable estimate by the user is fine if the CV says "about". Skip what the facts already answer.

Add the answers to `log/<year>.md` and `facts.yaml` before using them.

## 3. Choose the story

Decide, and tell the user in a few lines:

- the one thing the reader should remember
- the evidence for it, strongest first; that order decides what gets space
- what to leave out, and why
- for a vacancy: each requirement with its best evidence, and honestly which ones have none. Save
  this as `match.md` next to the vacancy. Use the vacancy's own terms where the facts support them.

## 4. Write the whole CV in one go

Write to a draft next to the current spec (`general.en.draft.yaml`, or `cv.draft.yaml`), so the
current CV stays as it is. Approved lines go in unchanged. Write the rest as one text, so lines
do not repeat each other and the profile sets up what the page then proves.

How good lines work:

- They say what was made or changed, for whom, and what came of it, in words an outsider knows.
- They are easy to say aloud. Articles and connecting words stay wherever a person would use them.
- They keep the user's wording and project names where those are already clear. Improve a line only
  when you can name what gets better.
- They open with whatever is strongest: usually a verb, sometimes a role ("Sole data analyst
  for...").
- They stay exactly as strong as the facts: shared work reads as shared, planned work as planned.
- The profile is two or three normal sentences: who this is, the best proof, the direction.

A line with no known result can still be good if it is specific and short. Do not dress it up.

## 5. Check and review

1. `uv run cv build <draft> --png`, then look at the image.
2. Start the `cv-critic` agent with only the path of the image and, if there is one, the vacancy.
   Do not pass your reasoning, the facts or these instructions: a fresh reader is the point.
3. Weigh its remarks. Fix what is right, ignore what conflicts with the facts or the user's
   choices. One round is enough.

## 6. Let the user choose

Show `uv run cv compare <current> <draft>` as old next to new, with a few words on why each new line
is better, and say which remarks from the critic you did not follow. For a full rewrite, offer
`uv run cv compare <current> <draft> --blind`: two unnamed images to choose from.

Then apply only what the user chose, approve those lines (`uv run cv approve <spec> <line>...`),
build the final PDF and delete the draft. Record a new general preference in `decisions.md`.

An approved line changes only when the user asks for it: `uv run cv release <spec> "<part of the
line>"`. Never release one to get a check to pass.

If the user has rejected the same line twice, stop rewriting it: ask what they would say if a
friend asked about that project, and build the line from that answer.
