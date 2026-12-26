// Lines that changed in another version of the open CV: the general one, or its translation.

import { app, busy, button, change, compare, el, group, guessed, hint, plain, run, call, row } from "./core.js";

/** The old text with the changes in it, or the two texts apart when most of it is different. */
export function changes(before, after) {
  const parts = compare(plain(before), plain(after));
  const same = parts.filter(([kind]) => kind === "same").reduce((sum, [, words]) => sum + words.trim().length, 0);
  if (same * 2 < plain(after).length) return [el("small", {}, el("del", { textContent: plain(before) })), plain(after)];
  return parts.map(([kind, words]) => kind === "same" ? words : el(kind === "new" ? "ins" : "del", { textContent: words }));
}

function updateCard({ id, before, after, below, guesses }) {
  return el("div", { className: "card" }, el("p", {}, before ? changes(before, after) : plain(after)), guessed(guesses),
    before ? null : el("small", { textContent: `New, goes below: ${plain(below)}` }),
    row(button(before ? "Use this" : "Add", () => change("/api/update/use", { update: id }), "main"),
      button(before ? "Keep the old text" : "Leave it out", () => change("/api/update/skip", { update: id }), "quiet")));
}

function updatesView(updates) {
  if (!updates.length) return null;
  return group("updates", "Changed in your general CV", updates.length, hint("This CV still has the old text. Lines that you rewrote for this job are not in this list."),
    updates.length > 1 ? row(button(`Use all ${updates.length}`, () => change("/api/update/use-all", {}))) : null, updates.map(updateCard));
}

function waitingView(all) {
  const waiting = all.filter(({ fromHere }) => fromHere);
  if (!waiting.length) return null;
  const open = id => { app.selected = null; change("/api/open", { vacancy: id }); };
  return group("waiting", "Vacancy CVs to update", waiting.length, hint("You changed lines here that these CVs still have in the old wording."),
    waiting.map(({ id, title, count }) => el("button", { type: "button", className: "link-row", onclick: () => open(id) },
      el("span", { textContent: title }), el("small", { textContent: `${count} ${count === 1 ? "line" : "lines"} to look at` }))));
}

function differenceCard({ id, kind, other, here, idea }, language) {
  const says = { changed: `Changed in the ${language} version`, new: `New in the ${language} version`, gone: `Not in the ${language} version any more` };
  const use = { changed: "Use this", new: "Add", gone: "Remove it here too" };
  return el("div", { className: "card" }, el("small", { textContent: other ? `${says[kind]}: ${plain(other)}` : says[kind] }),
    el("p", {}, idea && here ? changes(here, idea) : plain(idea || here)),
    row(idea === null ? null : button(use[kind], () => change("/api/difference/use", { difference: id }), kind === "gone" ? "" : "main"),
      button(kind === "new" ? "Leave it out" : "Keep it as it is", () => change("/api/difference/keep", { difference: id }), "quiet")));
}

const translate = () => run(async () => { app.selected = null; app.cv = await call("/api/translate", {}); }, "translate", "Translating your CV…");

/** The button for a translation. Without one yet, it makes the other version. */
function translateGroup({ exists, open, language }) {
  const working = busy.has("translate"), disabled = working || !app.cv.ai;
  if (!exists) return group("translate", `Make a version in ${language}`, 0,
    hint(`The AI translates your CV to ${language}. Your name and contact details are copied without the AI. When you change a line in one version later, the app shows it in the other.`),
    row(button(working ? "Translating…" : `Translate to ${language}`, translate, "", { disabled })));
  return open ? group("translate", "Translate everything again", 0,
    hint("This replaces the text of this version. The app keeps the present text in personal/translation/cv-before.md."),
    row(button(working ? "Translating…" : "Translate again", translate, "", { disabled }))) : null;
}

function differencesView({ open, language, original, differences }) {
  if (!differences.length) return null;
  const working = busy.has("translate"), disabled = working || !app.cv.ai;
  const other = open ? original : language;
  const left = differences.filter(difference => difference.idea === null).length;
  const work = () => run(async () => { app.cv = await call("/api/translate/changes", {}); }, "translate", "Translating…");
  return group("differences", `Changed in the ${other} version`, differences.length,
    left ? row(button(working ? "Translating…" : left === 1 ? "Translate this line" : `Translate these ${left} lines`, work, "main", { disabled })) : null,
    differences.map(difference => differenceCard(difference, other)));
}

/** What changed in other versions, and what else you can do with them. */
export function versionsView() {
  const { updates, waiting, translation } = app.cv.versions;
  const isGeneral = !app.cv.vacancy;
  return { changed: [updatesView(updates), waitingView(waiting), isGeneral ? differencesView(translation) : null],
    more: isGeneral ? translateGroup(translation) : null };
}
