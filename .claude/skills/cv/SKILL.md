---
name: cv
description: Go through the user's CV together, or tailor it to a vacancy. Use for any work on the text of a CV.
argument-hint: "[a section, a vacancy, or new facts]"
---

Goal: the strongest true CV for this person, one that gets them invited. $ARGUMENTS

1. Read `personal/facts.md` and `personal/cv.md`. For a vacancy, save it in
   `personal/vacancies/<company-role>/`, say honestly what does not match, and work on a `cv.md` there.
2. Go through the CV one section at a time. Offer a few options per line that really differ, say which
   is strongest and why, and let the user choose, mix or rewrite.
3. Put the choice in the CV, run `uv run cv build <cv.md>` and look at the image. Put new facts in
   `personal/facts.md`.
4. When all sections are done, give the `fact-checker` agent the paths of the facts and the CV, and the
   `recruiter` agent only the image and the vacancy. Show the user what they found.
