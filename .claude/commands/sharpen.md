---
description: Turn facts into strong CV bullets, one per project
argument-hint: "[fact IDs, a role, or draft bullets] [target role or language]"
---

Write CV bullets for: $ARGUMENTS

Read `personal/facts.yaml` (or `examples/facts.yaml`) and the `notes` of each entry first.
The user's own wording is raw material, not a draft: rewrite it, never just tidy it.

## Method, per project

1. **Find the point.** Answer for yourself: what was broken or missing before, what did the
   user change, who relies on it now, and which part would impress a hiring manager most?
2. **Pick one angle.** One project is one bullet. Lead with the strongest point; drop the rest.
3. **Write it:** `**Short label:** verb + what changed + scale or result`.
4. **Attack it.** Rewrite when any answer is yes:
   - Could any other analyst put this on their CV unchanged?
   - Does it describe a task ("maintained", "worked on") when the facts hold a result?
   - Does a word need explaining to someone outside the company?
   - Is it a clever phrase that hides what was built? Say what it is first, then the scale.
   - Would the user struggle to defend a word or number in an interview?

## Rules

- Fragment, not a sentence: no "I", no "which was", no full stop. At most 2 lines (~200
  characters) and one semicolon.
- Different opening verbs within a role. Not: responsible for, helped, worked on, various.
- Stronger means sharper, never bigger. Every claim and number comes from the facts, shared
  work stays shared ("co-led"), and planned work is not presented as done.
- Drop "the" and "a" where the line still reads naturally; never start a description with "the".
- Capitals: Title Case for bold labels and headings, sentence case in the text. Only real names
  get capitals there (Power BI, Azure DevOps). British spelling in English CVs.
- Name a tool only where it did the work. Leave out anything the notes keep off a CV.

## Output

Show the bullets with their fact IDs, then one line per bullet on the angle you chose. Ask at
most 3 questions, only for facts that would make a bullet clearly stronger. Save only after
the user approves.

## Example (fictional)

- Facts: made a stock report in Power BI, 6 warehouses, they used separate Excel files before,
  120 people use it weekly, built with one colleague.
- Weak: Worked on a Power BI report for stock which is used by 6 warehouses
- Strong: **Stock reporting:** Co-developed one Power BI report to replace separate Excel files
  at 6 warehouses; 120 weekly users
