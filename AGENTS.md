# cv-builder

**Goal:** the best possible CV: strong, true, and good enough to get the user invited.

Write freely from the facts, then check. Use the `/cv` skill for this.

- `personal/facts.md`: everything that is true about the user, in plain words.
- `personal/cv.md`: the CV. The user may edit it too, so read it again before changing it.
- `personal/vacancies/<company-role>/`: `vacancy.md` and the `cv.md` made for it.
- `src/cvbuilder/` and `templates/`: `uv run cv build` makes the PDF and the image.

**The one hard rule:** personal information never goes to GitHub. `personal/` is ignored by git and
has its own local history without a remote; commit there after changes. The hooks in `hooks/` check
every commit and push. Never bypass them.

Code: `uv run ruff check`, `uv run ruff format` and `uv run pytest` before a commit. Test data is fictional.
