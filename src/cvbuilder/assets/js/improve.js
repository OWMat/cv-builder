// The panel next to the CV: what to improve, or the line that is open.

import { $, app, busy, button, call, change, compare, drafts, editing, el, field, focusOn, group, guessed, highlight, hint, iconButton, matchBar,
  onShow, plain, redraw, row, run, show, sourced, undoable } from "./core.js";
import { isUnsaved, openLine, select, unchecked } from "./page.js";
import { sort } from "./career.js";
import { flowView, planCard, proposalsFor } from "./flow.js";
import { jobOf, jobView, jobsGroup, skipIdea } from "./job.js";
import { versionsView } from "./versions.js";
import { missingWords, planGroups, strangerGroup } from "./whole.js";

const KINDS = { name: "Your name", section: "Section", entry: "Employer, school or project", role: "Role", bullet: "Bullet point", text: "Text" };
const isHeading = line => ["section", "entry", "role", "name"].includes(line.kind);
const hasTip = line => line.tip && !line.contact;
const canAsk = line => !line.contact && !isHeading(line);

// --- The text of a line --------------------------------------------------------------------------

/** Put marks around the selected words, such as ** for bold. */
function wrap(box, before, after = before) {
  const { selectionStart: from, selectionEnd: to, value } = box;
  box.setRangeText(before + (value.slice(from, to) || "text") + after, from, to, "select");
  box.dispatchEvent(new Event("input"));
  box.focus();
}

function editor(line) {
  const hasRight = ["entry", "role"].includes(line.kind);
  const [left, right = ""] = hasRight ? line.text.split("||").map(side => side.trim()) : [line.text];
  const keys = [`edit:${line.text}`, `right:${line.text}`];
  const box = field("textarea", keys[0], left, { rows: 1, className: "words", ariaLabel: "The text of this line" });
  const side = hasRight ? field("input", keys[1], right, { ariaLabel: "On the right, such as a date", placeholder: "On the right, such as a date or place" }) : null;
  const forget = () => keys.forEach(key => drafts.delete(key));
  const save = async () => {
    const text = [box.value.trim(), side?.value.trim()].filter(Boolean).join(" || ");
    const part = document.activeElement === side ? "right" : "edit";
    await run(async () => {
      app.cv = await call("/api/change", { start: line.start, old: line.text, new: text });
      forget();
      if (!text) app.selected = null;  // the line is gone, and the next one should not open
      return undoable(text ? "Saved" : "Line removed");
    });
    // The field is new after a save, so put the cursor back, unless the user went somewhere else.
    if (app.selected?.start === line.start && document.activeElement === document.body) focusOn(`${part}:${app.selected.text}`);
  };
  const marks = [button("B", () => wrap(box, "**"), "icon", { title: "Bold", ariaLabel: "Bold", style: "font-weight: 700" }),
    button("I", () => wrap(box, "*"), "icon", { title: "Italic", ariaLabel: "Italic", style: "font-style: italic" }),
    iconButton("link", "Link", () => wrap(box, "[", "](https://)"))];
  const buttons = el("div", { className: "row", hidden: !isUnsaved(line) }, button("Save", save, "main"),
    button("Cancel", () => { forget(); show(); }, "quiet"));
  for (const input of [box, side].filter(Boolean)) {
    input.addEventListener("input", () => { buttons.hidden = false; });
    input.onkeydown = event => {
      if (event.key === "Enter") { event.preventDefault(); if (isUnsaved(line)) save(); }
      if (event.key === "Escape") { forget(); select(null); }
    };
  }
  return el("div", { className: "editor" }, toolbar(line, marks), box, side, buttons);
}

function adder(line) {
  const key = `add:${line.text}`;
  if (!editing.has(key)) return null;
  const box = field("textarea", key, "", { ariaLabel: "New line", placeholder: "Roughly what it should say. The AI can improve it after." });
  const kind = el("select", { ariaLabel: "Kind of line" }, Object.entries(KINDS).filter(([value]) => value !== "name")
    .map(([value, text]) => el("option", { value, textContent: text })));
  kind.value = ["role", "entry"].includes(line.kind) ? "bullet" : line.kind;
  const close = () => { editing.delete(key); drafts.delete(key); };
  const save = () => {
    const text = box.value, chosen = kind.value;
    if (!text.trim()) return;
    run(async () => {
      app.cv = await call("/api/add", { start: line.start, old: line.text, kind: chosen, text });
      close();
      return undoable("Line added");
    });
  };
  return el("div", { className: "card" }, el("strong", { textContent: "New line below this one" }), box,
    row(button("Add", save, "main"), kind, button("Cancel", () => { close(); show(); }, "quiet")));
}

/** Everything you can do with a line, in one row above its text. */
function toolbar(line, marks) {
  const place = { start: line.start, old: line.text };
  const add = () => { editing.add(`add:${line.text}`); show(); focusOn(`add:${line.text}`); };
  const remove = () => { app.selected = null; change("/api/change", { ...place, new: "" }, undoable("Line removed")); };
  return el("div", { className: "toolbar", role: "toolbar", ariaLabel: "Change this line" }, marks, el("span", { className: "divider" }),
    iconButton("up", "Move up", () => change("/api/move", { ...place, step: -1 })),
    iconButton("down", "Move down", () => change("/api/move", { ...place, step: 1 })), el("span", { className: "divider" }),
    iconButton("add", "Add below", add), el("span", { className: "space" }), iconButton("remove", "Remove", remove, "danger"));
}

// --- Suggestions ---------------------------------------------------------------------------------

function optionButton(line, option) {
  const parts = compare(plain(line.text), plain(option.text)).filter(([kind]) => kind !== "cut");
  const size = kinds => parts.filter(([kind]) => kinds.includes(kind)).reduce((sum, [, words]) => sum + words.trim().length, 0);
  const alike = size(["same"]) > size(["new"]);  // marking every word of a new sentence helps nobody
  const text = parts.map(([kind, words]) => {
    const pieces = highlight(words, option.guesses, "mark");
    return kind === "new" && alike ? el("span", { className: "new" }, pieces) : pieces;
  });
  return [el("button", { type: "button", className: "option",
    onclick: () => change("/api/change", { start: line.start, old: line.text, new: option.text, option: option.id }, undoable("Line changed")) },
    option.angle ? el("span", { className: "angle", textContent: option.angle }) : null,
    el("span", {}, text), option.reason ? el("small", { textContent: option.reason }) : null, guessed(option.guesses, option.checked)),
  sourced(option.cards, option.id)];
}

function options(line) {
  const others = line.options.filter(option => option.text !== line.text);
  const latest = others.findLast(option => option.round)?.round;
  const fresh = others.filter(option => latest && option.round === latest);
  const older = others.filter(option => !fresh.includes(option));
  return [fresh.map(option => optionButton(line, option)),
    older.length ? el("div", { className: "groups" }, group("older", "Earlier wordings", older.length,
      older.map(option => optionButton(line, option)))) : null];
}

/** Ask for options for one line. An empty request follows the tip. */
const suggest = (line, ask) => run(async () => {
  app.cv = await call("/api/suggest", { start: line.start, old: line.text, ask });
}, `ask:${line.text}`, "Writing options…");

function asker(line) {
  const key = `ask:${line.text}`;
  const working = busy.has(key), disabled = working || !app.cv.ai;
  const box = field("input", key, "", { ariaLabel: "What should change?", placeholder: "Or say what should change",
    title: line.tip ? "When this is empty, the AI follows the tip" : "" });
  const ask = text => { drafts.delete(key); suggest(line, text); };
  box.onkeydown = event => { if (event.key === "Enter" && !disabled) ask(box.value); };
  const quick = { Shorter: "Make it shorter.", "More exact": "Make it more exact, with a number or detail from my cards.", Plainer: "Say it in plainer words.",
    ...(app.cv.vacancy ? { "Closer to the job": "Bring forward what this vacancy asks for." } : {}) };
  return el("div", { className: "asker" }, el("h3", { textContent: "Suggestions" }),
    row(button(working ? "Writing…" : "Suggest", () => ask(box.value), "main", { disabled }),
      Object.entries(quick).map(([label, text]) => button(label, () => ask(text), "pill", { disabled }))), box,
    app.cv.ai ? null : hint("Add an API key in Settings to get suggestions."),
    line.asks.length ? hint(`You asked: ${line.asks.slice(-3).join(" → ")}`) : null);
}

function toCheck(line) {
  if (!line.unsure.length) return null;
  const done = remember => run(async () => {
    app.cv = await call("/api/confirm", { start: line.start, old: line.text, remember });
    app.know = await call("/api/knowledge");
  });
  return el("div", { className: "note-box warn" }, el("p", {}, "The AI added this. Is it true? ", el("strong", { textContent: line.unsure.join(" · ") })),
    row(button("Yes, and remember it", () => done(true)), button("Yes", () => done(false)), button("No, I'll change it", () => focusOn(`edit:${line.text}`))));
}

/** Things to know about the whole CV, such as a PDF that is still open in another program. */
const warnings = () => app.cv.warnings.map(text => el("p", { className: "note-box warn", textContent: text }));

/** The job, school or section that a line belongs to. */
function whereIs(line) {
  const above = app.cv.lines.slice(0, app.cv.lines.indexOf(line));
  const heading = isHeading(line) || line.contact ? null : above.findLast(({ kind }) => ["section", "entry", "role"].includes(kind));
  return heading ? el("small", { textContent: plain(heading.text.split("||")[0]) }) : null;
}

function lineView(line) {
  const title = line.contact && line.kind !== "name" ? "Contact details" : KINDS[line.kind];
  return [warnings(), el("div", { className: "head" }, el("div", {}, el("h2", { textContent: title }), whereIs(line)), iconButton("close", "Close", () => select(null))),
    editor(line), adder(line), toCheck(line), proposalsFor(line).map(planCard),
    line.tip ? el("p", { className: "note-box", textContent: line.tip }) : null,
    line.tip ? null : line.checks.map(text => el("p", { className: "note-box", textContent: text })),
    line.contact ? hint("The AI never sees your name and contact details.") : null,
    canAsk(line) ? [asker(line), options(line)] : [jobOf(line) ? jobView(jobOf(line)) : null, options(line)]];
}

// --- The whole CV --------------------------------------------------------------------------------

/** Start from an old CV, for someone who just opened the app. */
function starter() {
  const file = el("input", { type: "file", accept: ".pdf,.docx,.txt,.md", hidden: true });
  const name = field("input", "import:name", "", { placeholder: "Your name, as it is in the file", ariaLabel: "Your name" });
  const disabled = !app.cv.ai || busy.has("import");
  file.onchange = () => {
    const [chosen] = file.files;
    if (!chosen) return;
    run(async () => {
      const query = new URLSearchParams({ file: chosen.name, name: name.value });
      app.cv = await call(`/api/import?${query}`, chosen, {});
      drafts.delete("import:name");
      app.imported = app.cv.added;
      app.know = await call("/api/knowledge");
    }, "import", "Reading your old CV…");
  };
  return [el("p", {}, "Upload an old CV, and the app copies its text into this design. You can take that back with Undo."),
    name, row(button("Choose a file", () => name.value.trim() ? file.click() : focusOn("import:name"), "main", { disabled }), file),
    hint(app.cv.ai ? "Your name, email, phone number and LinkedIn page are taken out before the AI reads it. If your home address is in the file, remove it first."
      : "This needs an API key: add one in Settings.")];
}

/** Ask for options for every line with a tip, one by one, so the AI can reuse what it has read. */
async function followTips() {
  busy.set("tips", "Following the tips…");
  for (const line of app.cv.lines.filter(line => hasTip(line) && canAsk(line))) {
    await suggest(line, "");
    if (app.message) break;
  }
  busy.delete("tips");
  show();
}

const lineLink = (line, text) => el("button", { type: "button", className: "link-row", onclick: () => select(line) },
  el("small", { textContent: plain(line.text) }), el("span", { textContent: text }));

function idea(addition) {
  return el("div", { className: "card" }, el("p", {}, highlight(plain(addition.text), addition.guesses, "mark")),
    el("small", { textContent: addition.reason }), guessed(addition.guesses, addition.checked), sourced(addition.cards, addition.id),
    el("small", { textContent: addition.instead ? `Replaces: ${plain(addition.instead)}` : `Goes below: ${plain(addition.below)}` }),
    row(button(addition.instead ? "Replace" : "Add", () => change("/api/addition/use", { addition: addition.id }, undoable(addition.instead ? "Line changed" : "Line added")), "main"),
      button("Skip", () => skipIdea("/api/addition/skip", { addition: addition.id }, addition.text), "quiet")));
}

/** What the last review said, and the button for a new one. */
function reviewHead({ impression, requirements, by }) {
  const { vacancy, ai } = app.cv;
  const working = busy.has("review");
  const start = () => run(async () => {
    app.cv = await call("/api/review", {});
  }, "review", "Reading your CV as a recruiter…");
  const label = vacancy ? "Compare with the vacancy" : "Review my CV";
  const matches = Object.fromEntries(["strong", "partly", "missing"].map(match => [match, requirements.filter(asked => asked.match === match).length]));
  return el("div", { className: "review" },
    impression ? matchBar(matches) : hint(ai
      ? "The AI reads your CV as a recruiter who also knows your cards. It says what stands out, what is missing, and which lines you could add."
      : "Add an API key in Settings to use the AI."),
    impression ? el("p", { className: "lead", textContent: impression }) : null,
    row(button(working ? "Reading…" : impression ? "Review again" : label, start, impression ? "" : "main", { disabled: working || !ai }),
      impression && by ? el("small", { textContent: `Last time by ${by}` }) : null));
}

/** What the review found, as rows that you can open. */
function found({ requirements, additions }) {
  const names = { strong: "Strong", partly: "Partly", missing: "Missing" };
  const tips = app.cv.lines.filter(hasTip), count = tips.filter(canAsk).length;
  return [requirements.length ? group("asked", "What they ask for", requirements.length, el("ul", { className: "asked" }, requirements.map(({ requirement, match, explanation }) => el("li", {},
      el("span", { className: `match ${match}`, textContent: names[match] }), el("span", {}, requirement, el("small", { textContent: explanation })))))) : null,
    additions.length ? group("additions", "Lines you could add", additions.length, additions.map(idea)) : null,
    tips.length ? group("tips", "Lines that can be stronger", tips.length, tips.map(line => lineLink(line, line.tip)),
      count ? row(button(count === 1 ? "Write options for it" : `Write options for all ${count}`, followTips, "", { disabled: busy.size > 0 || !app.cv.ai })) : null) : null];
}

/** What the AI knows about your CV and your cards together. For a vacancy, that is how well you match. */
function reviewGroup() {
  const { review, vacancy } = app.cv;
  const tips = app.cv.lines.filter(hasTip).length;
  return group("review", vacancy ? "How you match this job" : "Review", review.additions.length + tips,
    vacancy ? missingWords() : null, reviewHead(review), el("div", { className: "groups" }, found(review)));
}

/** Ideas that you turned down. The AI reads them too, so it is good to see them. */
function rejectedGroup() {
  const { rejected } = app.cv;
  const why = { untrue: "Not true", style: "Not your style" }, kinds = { drop: "Leave out: ", first: "Move up: " };
  if (!rejected.length) return null;
  return group("rejected", "Ideas you skipped", rejected.length, hint("The AI gets this list, so that it does not propose these again."),
    rejected.map(idea => el("div", { className: "card" }, el("p", {}, kinds[idea.kind], plain(idea.text || idea.line)),
      idea.why ? el("small", { textContent: `${why[idea.why]}, for all your CVs` }) : null,
      row(button("Allow it again", () => change("/api/rejected/allow", { idea: idea.id }), "quiet")))));
}

function overview() {
  const { cv } = app;
  if (cv.isExample) return [warnings(), el("h2", { textContent: "Start with your old CV" }), starter(), hint("Or click a line on the page and type.")];
  const remarks = cv.lines.filter(line => line.checks.length);
  const lost = cv.lines.filter(line => !line.places.length), unsure = unchecked();
  const { changed, more } = versionsView();
  return [warnings(), flowView(),
    el("div", { className: "groups" },
      unsure.length ? group("unsure", "Check if this is true", unsure.length, hint("The AI added this, and your cards do not say it."),
        unsure.map(line => lineLink(line, line.unsure.join(" · ")))) : null,
      lost.length ? group("lost", "Not on the page yet", lost.length, lost.map(line => lineLink(line, KINDS[line.kind]))) : null,
      changed, cv.vacancy ? reviewGroup() : null,
      remarks.length ? group("checks", "Quick checks", remarks.length, remarks.map(line => lineLink(line, line.checks.join(" ")))) : null),
    hint("Click a line on the page to change it. A coloured line beside the page means that there is something to look at."),
    el("div", { className: "groups" },
      group("tools", "Or do one thing at a time", 0, el("div", { className: "groups" }, cv.vacancy ? null : reviewGroup(), planGroups(), jobsGroup(), strangerGroup())),
      rejectedGroup(), cv.vacancyText ? group("vacancy-text", "Text of the vacancy", 0, el("div", { className: "body", textContent: cv.vacancyText })) : null, more,
      cv.open ? null : group("import", "Start again from an old CV", 0, starter()))];
}

onShow(() => {
  const line = openLine();
  redraw($("improve"), line ? lineView(line) : overview());
  if (app.imported) { const note = app.imported; app.imported = null; sort(note); }
});
