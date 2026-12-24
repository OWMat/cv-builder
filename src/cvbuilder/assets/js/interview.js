// Questions to expect in the interview for the vacancy that is open.

import { $, app, busy, button, call, el, guessed, highlight, hint, onShow, redraw, row, run, show, view } from "./core.js";
import { answerBox } from "./career.js";

/** Show a card on the Career screen. */
function openCard(card) {
  $("search").value = card.title;
  view("career");
  show();
}

function questionView({ question, why, weak_point: isWeak, card: id, answer, guesses }, position) {
  const card = app.know.cards.find(card => card.id === id);
  return el("details", { className: "item", data: { key: `prepare:${app.cv.vacancy}:${position}` } },
    el("summary", {}, question, isWeak ? el("span", { className: "badge", textContent: "weak point" }) : null),
    hint(why), el("p", {}, highlight(answer, guesses, "mark")), guessed(guesses),
    card ? row(button(`Your card: ${card.title}`, () => openCard(card), "pill")) : [hint("None of your cards answers this yet. Tell the app what happened, and it goes into your cards."),
      answerBox(`prepared:${app.cv.vacancy}:${position}`, question, "interview")]);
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
