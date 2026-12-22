---
name: cv
description: Write, improve or tailor a CV from the fact base. Use for any work on the text of a CV.
argument-hint: "[path to a CV spec, or a vacancy (text, file or link)]"
---

Goal: the strongest true CV for this person, one that gets them invited. $ARGUMENTS

1. Read `personal/facts.yaml`, `personal/decisions.md` and the current CV. For a vacancy, work in
   `personal/applications/<company-role>/` and be honest about what does not match.
2. Write the whole CV as a draft next to the current one (`general.en.draft.yaml`).
3. Run `uv run cv build <draft> --png` and look at the page as a recruiter would. For a second
   opinion, give the `cv-critic` agent only the image and the vacancy.
4. Show the user the result and improve it with their reactions. Save new facts in the log and in
   `facts.yaml`.
5. When they are happy, replace the current CV with the draft and lock it with `uv run cv approve`.
