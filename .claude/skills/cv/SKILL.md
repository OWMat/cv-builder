---
name: cv
description: Write, improve or tailor the user's CV. Use for any work on the text of a CV.
argument-hint: "[a vacancy, new facts, or what to improve]"
---

Goal: the strongest true CV for this person, one that gets them invited. $ARGUMENTS

1. Read `personal/facts.md`. For a vacancy, save it in `personal/vacancies/<company-role>/` and say
   honestly what does not match.
2. Write the CV: `personal/cv.md`, or `cv.md` next to the vacancy.
3. Run `uv run cv build <cv.md>` and look at the image.
4. Give the `fact-checker` agent the paths of the facts and the CV, and the `recruiter` agent only the
   image and the vacancy. Use what helps.
5. Show the user the result. Put new facts in `personal/facts.md`.
