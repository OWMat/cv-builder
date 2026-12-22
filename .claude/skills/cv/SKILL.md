---
name: cv
description: Go through the user's CV together, or tailor it to a vacancy. Use for any work on the text of a CV.
argument-hint: "[a section, a vacancy, or new facts]"
---

Goal: the strongest true CV for this person, one that gets them invited. $ARGUMENTS

1. Read `personal/facts.md` and `personal/cv.md`. For a vacancy, save it in
   `personal/vacancies/<company-role>/`, say honestly what does not match, and work on a `cv.md` there.
2. Go through the CV in the editor, not in the chat. Start `uv run cv edit <cv.md>` in the background; the
   user picks, types and leaves notes there. The options are in `cv.options.json` next to the CV: a list of
   `{"line", "options", "note"}`, where `line` is the current text without its Markdown mark.
3. Wait in the background until `cv.request` appears next to the CV: the user asked for new options. Read
   the CV and the options again. Only lines with a note need work: add 2 or 3 options that really differ and
   are true, remove the ones they passed over, and empty the note. Their own wording shows what they like.
   Save the options first and then delete `cv.request`, so the page shows them. Then wait again.
4. When all sections are done, give the `fact-checker` agent the paths of the facts and the CV, and the
   `recruiter` agent only the image and the vacancy. Show the user what they found.
