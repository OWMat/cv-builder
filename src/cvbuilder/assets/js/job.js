// One job as a whole: better lines that belong together, and questions about what is missing.

import { app, busy, button, call, change, drafts, el, field, group, guessed, highlight, hint, plain, row, run, undoable } from "./core.js";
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
};

function proposalCard(job, { id, kind, line, text, reason, guesses }) {
  const [use, keep, done] = WORDS[kind];
  const label = { change: null, new: "New line", drop: "Better without this line" }[kind];
  return el("div", { className: "card" }, label ? el("span", { className: "angle", textContent: label }) : null,
    el("p", {}, kind === "change" ? changes(line, text) : kind === "drop" ? el("del", { textContent: plain(line) }) : highlight(plain(text), guesses, "mark")),
    el("small", { textContent: reason }), guessed(guesses),
    row(button(use, () => change("/api/job/use", { heading: job.text, proposals: [id] }, undoable(done)), kind === "drop" ? "" : "main"),
      button(keep, () => change("/api/job/skip", { heading: job.text, item: id }), "quiet")));
}

function questionCard(job, { question, why }) {
  const key = `job-answer:${job.text}:${question}`;
  const box = field("textarea", key, "", { rows: 2, placeholder: "Your answer, in your own words", ariaLabel: question });
  const save = () => box.value.trim() && run(async () => {
    app.cv = await call("/api/job/answer", { heading: job.text, question, answer: box.value });
    drafts.delete(key);
    app.know = await call("/api/knowledge");
    return { text: "Answer saved" };
  });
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
    proposals.length ? [el("h3", { textContent: "Better lines" }), proposals.map(proposal => proposalCard(job, proposal))] : null,
    by && !proposals.length && !questions.length && !fresh ? hint("There is nothing left to choose here.") : null);
}

/** All jobs, for the overview. */
export function jobsGroup() {
  const { jobs, lines } = app.cv;
  if (!jobs.length) return null;
  const open = jobs.reduce((sum, { proposals, questions }) => sum + proposals.length + questions.length, 0);
  const says = ({ proposals, questions, by }) => [proposals.length && `${proposals.length} better ${proposals.length === 1 ? "line" : "lines"}`,
    questions.length && `${questions.length} ${questions.length === 1 ? "question" : "questions"} for you`].filter(Boolean).join(", ") || (by ? "Done" : "Not rewritten yet");
  return group("jobs", "Rewrite a whole job", open, jobs.map(job => el("button", { type: "button", className: "link-row",
    onclick: () => select(lines.find(line => line.start === job.start)) }, el("span", { textContent: shortName(job) }), el("small", { textContent: says(job) }))));
}
