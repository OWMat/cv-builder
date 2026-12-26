// The cover letter for the vacancy that is open.

import { $, app, busy, button, call, drafts, el, field, hint, onShow, redraw, row, run, show } from "./core.js";

function letterView({ text, guesses }) {
  const key = `letter:${app.cv.vacancy}`, askKey = `ask-letter:${app.cv.vacancy}`;
  const box = field("textarea", key, text, { rows: 16, ariaLabel: "Your letter", placeholder: "Write your letter here, or let the AI make a first version." });
  const isChanged = () => drafts.has(key) && drafts.get(key) !== text;
  const save = () => run(async () => { app.cv = await call("/api/letter", { text: box.value }); drafts.delete(key); return { text: "Letter saved" }; });
  const buttons = el("div", { className: "row", hidden: !isChanged() }, button("Save", save, "main"),
    button("Cancel", () => { drafts.delete(key); show(); }, "quiet"));
  box.addEventListener("input", () => { buttons.hidden = !isChanged(); });
  const ask = field("input", askKey, "", { ariaLabel: "What should the letter say?",
    placeholder: text ? "What should change?" : "Anything it should mention? (optional)" });
  const working = busy.has("letter");
  const write = () => run(async () => {
    app.cv = await call("/api/letter/write", { ask: ask.value });
    drafts.delete(askKey);
  }, "letter", "Writing your letter…");
  // The AI changes the saved letter, so text that is not saved yet has to be saved first.
  const disabled = working || !app.cv.ai || isChanged();
  return [el("h2", { textContent: "Letter" }), ask,
    row(button(working ? "Writing…" : text ? "Change it" : "Write a first version", write, text ? "" : "main", { disabled })),
    guesses.length ? el("div", { className: "note-box warn" }, "Your cards do not say this. Is it true?",
      el("ul", {}, guesses.map(textContent => el("li", { textContent })))) : null,
    box, buttons, hint("The letter gets the look, name and contact details of this CV.")];
}

onShow(() => {
  if (!app.cv.vacancy && ["letter", "interview"].includes(document.body.dataset.tab)) document.body.dataset.tab = "improve";
  $("tab-letter").hidden = !app.cv.vacancy;
  if (app.cv.vacancy) redraw($("letter"), letterView(app.cv.letter));
});
