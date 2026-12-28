// Improve my CV: a few questions, then one list of proposals, then a fresh look at the result.

import { app, busy, button, call, change, el, hint, row, run, undoable } from "./core.js";
import { answeredView, proposalCard, questionCard, skipIdea } from "./job.js";
import { strangerSays } from "./whole.js";

const STEPS = { questions: "Questions", proposals: "Proposals", look: "A fresh look" };
const WHOLE = { text: "" };  // questions about the whole CV do not belong to one job

const work = (path, text) => run(async () => {
  app.cv = await call(`/api/improve/${path}`, {});
  app.know = await call("/api/knowledge");
}, "improve", text);
const propose = () => work("propose", "Looking for what can be better…");
const look = () => work("look", "Reading your CV for the first time…");
async function start() {
  const before = app.cv.open;
  await work("ask", "Reading your CV…");
  // Without questions there is nothing to wait for.
  if (!app.message && app.cv.open === before && !app.cv.improve.questions.length) await propose();
}

/** The proposals of this list for one line, to show when that line is open. */
export const proposalsFor = line => app.cv.whole.plan.proposals.filter(({ line: text }) => text === line.text);

export const planCard = proposal => proposalCard(proposal,
  done => change("/api/plan/use", { proposals: [proposal.id] }, undoable(done)),
  () => skipIdea("/api/plan/skip", { item: proposal.id }, proposal.text));

function questionsStep(questions, disabled) {
  return [questions.length ? hint("Answer what you know, in your own words. You can leave the rest open.") : null,
    questions.map(question => questionCard(WHOLE, question)), answeredView(WHOLE),
    row(button("Make proposals", propose, "main", { disabled }))];
}

function proposalsStep(disabled) {
  const { plan } = app.cv.whole;
  const proposals = plan.aim === "improve" ? plan.proposals : [];
  const useAll = () => change("/api/plan/use", { proposals: proposals.map(({ id }) => id) }, undoable(`${proposals.length} lines changed`));
  return [proposals.length ? hint("One list for the whole CV, the most important first. Use what you like and skip the rest.")
    : hint("There is nothing left to choose here."),
  answeredView(WHOLE), proposals.map(planCard),
  row(button(proposals.length ? "Go on without the rest" : "Let a stranger read it", look, proposals.length ? "" : "main", { disabled }),
    proposals.length > 1 ? button(`Use all ${proposals.length}`, useAll, "quiet", { disabled }) : null)];
}

const steps = now => el("ol", { className: "steps" }, Object.entries(STEPS).map(([step, textContent]) =>
  el("li", { textContent, ariaCurrent: step === now ? "step" : null })));

/** The first thing in the panel: where you are, and what to do next. */
export function flowView() {
  const { improve: { step, questions }, ai, vacancy } = app.cv;
  const working = busy.has("improve"), disabled = working || !ai;
  const title = el("h2", { textContent: vacancy ? "Improve this CV for the job" : "Improve your CV" });
  if (!step) return el("div", { className: "flow" }, title,
    hint(ai ? "The AI first asks what it does not know yet. Then it gives one list of proposals, and at the end a stranger reads the result. Nothing changes until you choose it."
      : "Add an API key in Settings to use the AI."),
    row(button(working ? "Reading…" : "Start", start, "main", { disabled })));
  const view = { questions: () => questionsStep(questions, disabled), proposals: () => proposalsStep(disabled), look: strangerSays }[step]();
  return el("div", { className: "flow" }, el("div", { className: "head" }, title, button("Start again", start, step === "look" ? "" : "quiet", { disabled })),
    steps(step), view);
}
