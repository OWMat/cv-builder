// The CV as a whole: how a stranger reads it, how it fits a job, and what can go.

import { app, busy, button, call, change, el, group, hint, plain, row, run, undoable } from "./core.js";
import { proposalCard } from "./job.js";
import { select } from "./page.js";

const NO_AI = "Add an API key in Settings to use the AI.";

/** What someone gets from this CV who knows nothing else about you. */
export function strangerGroup() {
  const { by, who, sticks, doubts } = app.cv.whole.stranger;
  const working = busy.has("stranger"), disabled = working || !app.cv.ai;
  const look = () => run(async () => { app.cv = await call("/api/stranger", {}); }, "stranger", "Reading your CV for the first time…");
  return group("stranger", "What a stranger sees", doubts.length, by ? [
    el("p", { textContent: who }),
    sticks.length ? [el("h3", { textContent: "What sticks" }), el("ul", {}, sticks.map(textContent => el("li", { textContent })))] : null,
    doubts.length ? [el("h3", { textContent: "Where they hesitate" }), doubts.map(({ line, doubt }) => el("button", { type: "button", className: "link-row",
      onclick: () => select(app.cv.lines.find(({ text }) => text === line)) }, el("small", { textContent: plain(line) }), el("span", { textContent: doubt })))] : null,
  ] : hint(app.cv.ai ? "The review also knows your cards. This reader gets only your CV, just like a recruiter, and says who they think you are and where they hesitate." : NO_AI),
  row(button(working ? "Reading…" : by ? "Look again" : "Let a stranger read it", look, by ? "" : "main", { disabled })));
}

const AIMS = {
  fit: ["Fit this CV to the job", "Make a proposal", "The AI reads the vacancy, this CV and your cards. It proposes what to reword, add, move up or leave out for this job. Your general CV stays as it is."],
  cut: ["Make it one page", "Find what can go", "The AI proposes which lines can go or be shorter, starting with the ones that you will miss least."],
};

/** Words of the vacancy that are not on this CV. This needs no AI. */
function missingWords() {
  const { words } = app.cv.whole;
  if (!words.length) return null;
  const known = words.some(({ known }) => known);
  return [el("h3", { textContent: "In the vacancy, not on this CV" }),
    el("div", { className: "words-list" }, words.map(({ word, known }) => el("span", { className: known ? "word known" : "word", textContent: word }))),
    hint(`${known ? "The blue ones are in your cards. " : ""}Only add what is true.`)];
}

function planGroup(aim) {
  const { plan } = app.cv.whole, isThis = plan.aim === aim, proposals = isThis ? plan.proposals : [];
  const [title, label, text] = AIMS[aim];
  const working = busy.has(`plan:${aim}`), disabled = working || !app.cv.ai;
  const start = () => run(async () => { app.cv = await call("/api/plan", { aim }); }, `plan:${aim}`, "Looking at your whole CV…");
  const use = (ids, done) => change("/api/plan/use", { proposals: ids }, undoable(done));
  return group(`plan-${aim}`, title, proposals.length, aim === "fit" ? missingWords() : null,
    isThis ? null : hint(app.cv.ai ? text : NO_AI),
    row(button(working ? "Looking…" : isThis ? "Make a new one" : label, start, isThis ? "" : "main", { disabled }),
      proposals.length > 1 ? button(`Use all ${proposals.length}`, () => use(proposals.map(({ id }) => id), `${proposals.length} lines changed`)) : null),
    proposals.map(proposal => proposalCard(proposal, done => use([proposal.id], done), () => change("/api/plan/skip", { item: proposal.id }))),
    isThis && !proposals.length ? hint("There is nothing left to choose here.") : null);
}

/** Each row is only there when it is useful. */
export const planGroups = () => [app.cv.vacancy ? planGroup("fit") : null, app.cv.pages > 1 ? planGroup("cut") : null];
