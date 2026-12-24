// The panel next to the CV: what to improve, or the line that is open.

import { $, app, busy, button, call, change, compare, drafts, editing, el, field, focusOn, guessed, highlight, hint, onShow, plain,
  redraw, row, run, show } from "./core.js";
import { isUnsaved, openLine, select } from "./page.js";
import { sort } from "./career.js";
import { versionsView } from "./versions.js";

const KINDS = { name: "Your name", section: "Section", entry: "Employer, school or project", role: "Role", bullet: "Bullet", text: "Text" };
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
  const save = () => {
    const text = [box.value.trim(), side?.value.trim()].filter(Boolean).join(" || ");
    forget();
    if (!text) app.selected = null;  // the line is gone, and the next one should not open
    change("/api/change", { start: line.start, old: line.text, new: text });
  };
  const marks = el("div", { className: "marks" },
    button("B", () => wrap(box, "**"), "quiet", { title: "Bold", style: "font-weight: 700" }),
    button("I", () => wrap(box, "*"), "quiet", { title: "Italic", style: "font-style: italic" }),
    button("Link", () => wrap(box, "[", "](https://)"), "quiet"));
  const buttons = el("div", { className: "row", hidden: !isUnsaved(line) }, button("Save", save, "main"),
    button("Cancel", () => { forget(); show(); }, "quiet"));
  for (const input of [box, side].filter(Boolean)) {
    input.addEventListener("input", () => { buttons.hidden = false; });
    input.onkeydown = event => {
      if (event.key === "Enter") { event.preventDefault(); if (isUnsaved(line)) save(); }
      if (event.key === "Escape") { forget(); select(null); }
    };
  }
  return el("div", { className: "editor" }, box, side, marks, buttons);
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
    close();
    change("/api/add", { start: line.start, old: line.text, kind: chosen, text });
  };
  return el("div", { className: "card" }, el("strong", { textContent: "New line below this one" }), box,
    row(button("Add", save, "main"), kind, button("Cancel", () => { close(); show(); }, "quiet")));
}

function tools(line) {
  const place = { start: line.start, old: line.text };
  const add = () => { editing.add(`add:${line.text}`); show(); focusOn(`add:${line.text}`); };
  const remove = () => { app.selected = null; change("/api/change", { ...place, new: "" }); };
  return el("div", { className: "row tools" }, button("Move up", () => change("/api/move", { ...place, step: -1 }), "quiet"),
    button("Move down", () => change("/api/move", { ...place, step: 1 }), "quiet"),
    button("Add below", add, "quiet"), button("Remove", remove, "quiet danger"));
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
  return el("button", { type: "button", className: "option",
    onclick: () => change("/api/change", { start: line.start, old: line.text, new: option.text, option: option.id }) },
    option.angle ? el("span", { className: "angle", textContent: option.angle }) : null,
    el("span", {}, text), option.reason ? el("small", { textContent: option.reason }) : null, guessed(option.guesses));
}

function options(line) {
  const others = line.options.filter(option => option.text !== line.text);
  const latest = others.findLast(option => option.round)?.round;
  const fresh = others.filter(option => latest && option.round === latest);
  const older = others.filter(option => !fresh.includes(option));
  return [fresh.map(option => optionButton(line, option)),
    older.length ? el("details", { data: { key: `older:${line.start}` } }, el("summary", { textContent: `Earlier wordings (${older.length})` }),
      older.map(option => optionButton(line, option))) : null];
}

/** Ask for options for one line. An empty request follows the tip. */
const suggest = (line, ask) => run(async () => {
  app.cv = await call("/api/suggest", { start: line.start, old: line.text, ask });
}, `ask:${line.text}`, "Writing options…");

function asker(line) {
  const key = `ask:${line.text}`;
  const working = busy.has(key), disabled = working || !app.cv.ai;
  const box = field("input", key, "", { ariaLabel: "What should change?", placeholder: line.tip ? "Or say what should change; empty follows the tip" : "Or say what should change" });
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

function lineView(line) {
  return [warnings(), el("div", { className: "head" }, el("h2", { textContent: line.contact && line.kind !== "name" ? "Contact details" : KINDS[line.kind] }), button("Close", () => select(null), "quiet")),
    editor(line), toCheck(line),
    line.tip ? el("p", { className: "note-box", textContent: line.tip }) : null,
    line.tip ? null : line.checks.map(text => el("p", { className: "note-box", textContent: text })),
    line.contact ? hint("The AI never sees your name and contact details.") : null,
    canAsk(line) ? [asker(line), options(line)] : options(line),
    tools(line), adder(line)];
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
    el("small", { textContent: addition.reason }), guessed(addition.guesses),
    el("small", { textContent: addition.instead ? `Replaces: ${plain(addition.instead)}` : `Goes below: ${plain(addition.below)}` }),
    row(button(addition.instead ? "Replace" : "Add", () => change("/api/addition/use", { addition: addition.id }), "main"),
      button("Skip", () => change("/api/addition/skip", { addition: addition.id }), "quiet")));
}

function reviewView({ impression, requirements, additions, by }) {
  const names = { strong: "Strong", partly: "Partly", missing: "Missing" };
  const tips = app.cv.lines.filter(hasTip), count = tips.filter(canAsk).length, working = busy.has("review");
  const label = app.cv.vacancy ? "Compare with the vacancy" : "Review my CV";
  const start = () => run(async () => { app.cv = await call("/api/review", {}); }, "review", "Reading your CV as a recruiter…");
  return [
    el("div", { className: "head" }, el("h2", { textContent: app.cv.vacancy ? "How you match" : "Review" }),
      button(working ? "Reading…" : impression ? "Read it again" : label, start, impression ? "" : "main", { disabled: working || !app.cv.ai })),
    impression ? el("p", { textContent: impression }) : hint(app.cv.ai
      ? "The AI reads your CV as a recruiter who also knows your cards. It says what stands out, what is missing, and which lines you could add."
      : "Add an API key in Settings to use the AI."),
    impression && by ? hint(`By ${by}`) : null,
    requirements.length ? el("ul", { className: "asked" }, requirements.map(({ requirement, match, explanation }) => el("li", {},
      el("span", { className: `match ${match}`, textContent: names[match] }), el("span", {}, requirement, el("small", { textContent: explanation }))))) : null,
    additions.length ? [el("h3", { textContent: "Lines you could add" }), additions.map(idea)] : null,
    tips.length ? [el("h3", { textContent: "Lines that can be stronger" }), tips.map(line => lineLink(line, line.tip)),
      count ? row(button(count === 1 ? "Write options for it" : `Write options for all ${count}`, followTips, "", { disabled: busy.size > 0 || !app.cv.ai })) : null] : null];
}

function overview() {
  const { cv } = app;
  const remarks = cv.lines.filter(line => line.checks.length);
  const lost = cv.lines.filter(line => !line.places.length);
  return [warnings(),
    lost.length ? [el("h3", { textContent: "Not on the page yet" }), lost.map(line => lineLink(line, KINDS[line.kind]))] : null,
    cv.isExample ? [el("h2", { textContent: "Start with your old CV" }), starter(),
      hint("Or click a line on the page and type.")] : hint("Click a line on the page to change it."),
    cv.isExample ? null : versionsView(),
    cv.isExample ? null : reviewView(cv.review),
    remarks.length && !cv.isExample ? el("details", { open: !cv.review.impression, data: { key: "checks" } },
      el("summary", { textContent: `Quick checks (${remarks.length})` }), remarks.map(line => lineLink(line, line.checks.join(" ")))) : null,
    cv.vacancyText ? el("details", { data: { key: "vacancy-text" } }, el("summary", { textContent: "Text of the vacancy" }),
      el("div", { className: "body", textContent: cv.vacancyText })) : null,
    cv.isExample || cv.open ? null : el("details", { data: { key: "import" } }, el("summary", { textContent: "Start again from an old CV" }), starter())];
}

onShow(() => {
  const line = openLine();
  redraw($("improve"), line ? lineView(line) : overview());
  if (app.imported) { const note = app.imported; app.imported = null; sort(note); }
});
