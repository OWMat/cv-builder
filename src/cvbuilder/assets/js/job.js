// One job as a whole: better lines that belong together, and questions about what is missing.

import { app, busy, button, call, change, drafts, el, field, group, guessed, highlight, hint, plain, recall, remember, row, run, show, sourced,
  undoable } from "./core.js";
import { noteCard, sort } from "./career.js";
import { select } from "./page.js";
import { talkButton } from "./talk.js";
import { changes } from "./versions.js";

export const jobOf = line => app.cv.jobs.find(job => job.start === line.start && job.text === line.text);
const shortName = job => plain(job.text.split("||")[0]).split(" | ")[0].trim();

const rewrite = job => run(async () => {
  app.cv = await call("/api/job/rewrite", { start: job.start, old: job.text });
  app.know = await call("/api/knowledge");
}, `job:${job.text}`, "Rewriting this job…");

const WORDS = {
  change: ["Use this", "Keep the old text", "Line changed"],
  new: ["Add", "Leave it out", "Line added"],
  drop: ["Remove this line", "Keep it", "Line removed"],
  first: ["Move it up", "Leave it there", "Line moved"],
};

/** Skip an idea. The app remembers that, and you can say why if you want. */
export const skipIdea = (path, data, text) => run(async () => {
  app.cv = await call(path, data);
  const idea = app.cv.skipped;
  const because = why => () => change("/api/rejected/why", { idea, why }, { text: "Noted, for all your CVs" });
  return { text: "Skipped, and it will not come back.", actions: text ? [["It is not true", because("untrue")], ["Not my style", because("style")]] : [] };
});

/** One proposal of the AI. `use` gets what to say when it is done. */
export function proposalCard({ id, kind, line, text, reason, guesses, cards, checked }, use, skip) {
  const [yes, no, done] = WORDS[kind];
  const label = { change: null, new: "New line", drop: "Better without this line", first: "Put this first" }[kind];
  return el("div", { className: "card" }, label ? el("span", { className: "angle", textContent: label }) : null,
    el("p", {}, kind === "change" ? changes(line, text) : kind === "drop" ? el("del", { textContent: plain(line) }) : kind === "first" ? plain(line) : highlight(plain(text), guesses, "mark")),
    el("small", { textContent: reason }), guessed(guesses, checked), sourced(cards, id),
    row(button(yes, () => use(done), kind === "drop" ? "" : "main"), button(no, skip, "quiet")));
}

let answered = recall("answered");  // notes with an answer that was given beside the CV
/** What the AI wants to put in your cards after an answer, right where you gave it. */
export function answeredView({ text }) {
  const notes = answered.filter(({ cv, job }) => cv === app.cv.open && job === text)
    .map(({ note }) => app.know.notes.find(({ id }) => id === note)).filter(Boolean);
  return notes.length ? [el("h3", { textContent: "Also keep this in your cards?" }), hint("Then every CV can use it, not only this one."), notes.map(noteCard)] : null;
}

export function questionCard(job, { question, why }) {
  const key = `job-answer:${job.text}:${question}`;
  const box = field("textarea", key, "", { rows: 2, placeholder: "Your answer, in your own words", ariaLabel: question });
  const save = async () => {
    if (!box.value.trim()) return;
    let note = "";
    await run(async () => {
      app.cv = await call("/api/job/answer", { heading: job.text, question, answer: box.value });
      note = app.cv.added;
      drafts.delete(key);
      app.know = await call("/api/knowledge");
      const open = answered.filter(({ note }) => app.know.notes.some(({ id }) => id === note));
      remember("answered", answered = [...open, { cv: app.cv.open, job: job.text, note }]);
      return { text: "Answer saved" };
    });
    if (note && app.cv.ai) sort(note);
  };
  const skip = () => { drafts.delete(key); change("/api/job/skip", { heading: job.text, item: question }); };
  return el("div", { className: "card" }, el("p", {}, el("strong", { textContent: question })), hint(why), box,
    row(button("Save answer", save), talkButton(key), button("Skip", skip, "quiet")));
}

/** What you can do with a job as a whole, below its heading in the panel. */
export function jobView(job) {
  const { proposals, questions, by, fresh } = job;
  const working = busy.has(`job:${job.text}`), disabled = working || !app.cv.ai;
  const label = working ? "Rewriting…" : fresh ? "Rewrite with your answers" : by ? "Rewrite again" : "Rewrite this job";
  return el("div", { className: "asker" }, el("h3", { textContent: "The lines of this job" }),
    by ? null : hint(app.cv.ai ? "The AI reads all lines below this heading together with your cards. It proposes better lines, says which one can go, and asks for facts that would make them stronger."
      : "Add an API key in Settings to use the AI."),
    row(button(label, () => rewrite(job), by && !fresh ? "" : "main", { disabled }),
      proposals.length > 1 ? button(`Use all ${proposals.length}`, () => change("/api/job/use", { heading: job.text, proposals: proposals.map(({ id }) => id) },
        undoable(`${proposals.length} lines changed`))) : null),
    questions.length ? [el("h3", { textContent: "Your answer would make it stronger" }), questions.map(question => questionCard(job, question))] : null,
    answeredView(job),
    proposals.length ? [el("h3", { textContent: "Better lines" }), proposals.map(proposal => proposalCard(proposal,
      done => change("/api/job/use", { heading: job.text, proposals: [proposal.id] }, undoable(done)),
      () => skipIdea("/api/job/skip", { heading: job.text, item: proposal.id }, proposal.text)))] : null,
    by && !proposals.length && !questions.length && !fresh ? hint("There is nothing left to choose here.") : null);
}

/** Rewrite the jobs that were not done yet, one by one. A job that fails stops the rest. */
async function rewriteAll(jobs) {
  busy.set("jobs", "Rewriting your jobs…");
  for (const job of jobs) {
    await rewrite(job);
    if (app.message) break;
  }
  busy.delete("jobs");
  show();
}

/** All jobs, for the overview. */
export function jobsGroup() {
  const { jobs, lines } = app.cv;
  if (!jobs.length) return null;
  const open = jobs.reduce((sum, { proposals, questions }) => sum + proposals.length + questions.length, 0);
  const says = ({ proposals, questions, by }) => [proposals.length && `${proposals.length} better ${proposals.length === 1 ? "line" : "lines"}`,
    questions.length && `${questions.length} ${questions.length === 1 ? "question" : "questions"} for you`].filter(Boolean).join(", ") || (by ? "Done" : "Not rewritten yet");
  const todo = jobs.filter(({ by }) => !by);
  return group("jobs", "Rewrite a whole job", open, jobs.map(job => el("button", { type: "button", className: "link-row",
    onclick: () => select(lines.find(line => line.start === job.start)) }, el("span", { textContent: shortName(job) }), el("small", { textContent: says(job) }))),
    todo.length > 1 ? row(button(`Rewrite all ${todo.length}`, () => rewriteAll(todo), "", { disabled: busy.size > 0 || !app.cv.ai })) : null);
}
