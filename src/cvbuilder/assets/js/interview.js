// Questions to expect in the interview for the vacancy that is open.

import { $, app, busy, button, call, drafts, el, field, guessed, highlight, hint, onShow, redraw, row, run, show, view } from "./core.js";
import { addNote } from "./career.js";
import { talkButton } from "./talk.js";

/** Show a card on the Career screen. */
function openCard(card) {
  $("search").value = card.title;
  view("career");
  show();
}

function questionView({ question, why, weak_point: isWeak, card: id, answer, guesses, feedback }, position) {
  const card = app.know.cards.find(card => card.id === id);
  return el("details", { className: "item", data: { key: `prepare:${app.cv.vacancy}:${position}` } },
    el("summary", {}, question, isWeak ? el("span", { className: "badge", textContent: "weak point" }) : null),
    hint(why), el("p", {}, highlight(answer, guesses, "mark")), guessed(guesses),
    card ? row(button(`Your card: ${card.title}`, () => openCard(card), "pill")) : hint("None of your cards answers this yet. Save your answer as a note, and it goes into your cards."),
    practice(question, feedback, `prepared:${app.cv.vacancy}:${position}`));
}

/** Say your answer out loud or type it, and hear what an interviewer would think. */
function practice(question, feedback, key) {
  const working = busy.has(key);
  const box = field("textarea", key, "", { rows: 3, placeholder: "Practise your answer", ariaLabel: `Your answer to: ${question}` });
  const ask = () => box.value.trim() && run(async () => { app.cv = await call("/api/interview/practise", { question, answer: box.value }); }, key, "Listening to your answer…");
  const save = async () => {
    const text = `Question: ${question}\nAnswer: ${box.value}`;
    if (box.value.trim() && await addNote(() => call("/api/note", { text, source: "interview" }))) { drafts.delete(key); show(); }
  };
  return [box, row(button(working ? "Listening…" : "Get feedback", ask, "main", { disabled: working || !app.cv.ai }), talkButton(key), button("Save as a note", save, "quiet")),
    feedback ? el("div", { className: "note-box" }, feedback.good ? el("p", { textContent: feedback.good }) : null, el("p", {}, el("strong", { textContent: "Better: " }), feedback.better),
      el("p", {}, el("strong", { textContent: "They may ask next: " }), feedback.follow_up)) : null];
}

function interviewView({ questions, by }) {
  const working = busy.has("prepare");
  const start = () => run(async () => { app.cv = await call("/api/interview/prepare", {}); }, "prepare", "Thinking of the questions they will ask…");
  return [el("div", { className: "head" }, el("h2", { textContent: "Interview" }),
    button(working ? "Thinking…" : questions.length ? "Make a new list" : "Prepare me", start, questions.length ? "" : "main", { disabled: working || !app.cv.ai })),
  questions.length ? hint(`Questions you are likely to get, by ${by}. Click one to see how you could answer it.`)
    : hint(app.cv.ai ? "The AI reads the vacancy, your CV and your cards. It gives the questions that you are likely to get, also about your weak points, and says which story from your cards answers them."
      : "Add an API key in Settings to use the AI."),
  questions.map(questionView)];
}

onShow(() => {
  $("tab-interview").hidden = !app.cv.vacancy;
  if (app.cv.vacancy) redraw($("interview"), interviewView(app.cv.preparation));
});
