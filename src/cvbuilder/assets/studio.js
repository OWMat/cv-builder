"use strict";

const $ = id => document.getElementById(id);
const busy = new Map();      // what the AI is working on, with a text for the status line
const drafts = new Map();    // text in fields that is not saved yet, so a refresh never loses it
const editing = new Set();   // forms that are open
let selected = null;         // the line of the CV that is open
let reviewOpen = false;
let cv = null;               // the last state of the CV
let know = null;             // the last state of the knowledge base
let setup = null;            // the last state of the settings
let questions = [];
let message = "";

// --- Building blocks -----------------------------------------------------------------------------

function el(tag, props = {}, ...children) {
  const { data, ...rest } = props;
  const node = Object.assign(document.createElement(tag), rest);
  Object.assign(node.dataset, data);
  node.append(...children.flat(Infinity).filter(child => child !== null && child !== undefined && child !== false));
  return node;
}

const button = (text, onclick, className = "", more = {}) =>
  el("button", { type: "button", textContent: text, onclick, className, ...more });

/** A field that keeps its text and the cursor when the page is refreshed. */
function field(tag, key, value, props = {}) {
  const node = el(tag, { ...props, value: drafts.get(key) ?? value, data: { key } });
  node.addEventListener("input", () => drafts.set(key, node.value));
  return node;
}

/** Redraw a part of the page, with the focus where it was. */
function redraw(parent, ...children) {
  const active = parent.contains(document.activeElement) ? document.activeElement : null;
  const { key } = active?.dataset ?? {};
  const range = key && active.selectionStart !== undefined ? [active.selectionStart, active.selectionEnd] : null;
  const open = new Set([...parent.querySelectorAll("details[open][data-key]")].map(node => node.dataset.key));
  parent.replaceChildren(...children.flat(Infinity).filter(Boolean));
  for (const node of parent.querySelectorAll("details[data-key]")) node.open ||= open.has(node.dataset.key);
  if (!key) return;
  const again = [...parent.querySelectorAll("[data-key]")].find(node => node.dataset.key === key);
  again?.focus();
  if (range && again?.setSelectionRange) again.setSelectionRange(...range);
}

const plain = text => text.replace(/\*+/g, "").replace(/\[(.+?)\]\(.+?\)/g, "$1").replace(/\s*\|\|\s*/, "  ·  ");

/** Text with the parts that match one of the pieces inside a tag. */
function highlight(text, pieces, tag) {
  const found = pieces.map(plain).filter(piece => piece && text.includes(piece)).sort((a, b) => b.length - a.length);
  if (!found.length) return [text];
  const pattern = new RegExp(`(${found.map(p => p.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`);
  return text.split(pattern).filter(Boolean).map(part => found.includes(part) ? el(tag, { textContent: part }) : part);
}

/** Compare two texts word by word. Returns [kind, words] with kind "same", "new" or "cut". */
function compare(before, after) {
  const a = before.split(/(\s+)/).filter(Boolean), b = after.split(/(\s+)/).filter(Boolean);
  if (a.length * b.length > 4e6) return [["cut", before], ["new", after]];
  const table = Array.from({ length: a.length + 1 }, () => new Uint16Array(b.length + 1));
  for (let i = a.length - 1; i >= 0; i--)
    for (let j = b.length - 1; j >= 0; j--)
      table[i][j] = a[i] === b[j] ? table[i + 1][j + 1] + 1 : Math.max(table[i + 1][j], table[i][j + 1]);
  const parts = [];
  const add = (kind, word) => parts.at(-1)?.[0] === kind ? parts.at(-1)[1] += word : parts.push([kind, word]);
  let i = 0, j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { add("same", a[i]); i++; j++; }
    else if (j >= b.length || (i < a.length && table[i + 1][j] >= table[i][j + 1])) add("cut", a[i++]);
    else add("new", b[j++]);
  }
  return parts;
}

// --- Talking to the server -----------------------------------------------------------------------

async function call(path, data, headers = { "Content-Type": "application/json" }) {
  const body = data instanceof Blob ? data : JSON.stringify(data);
  const request = data === undefined ? {} : { method: "POST", headers: { ...headers, "X-CV-Studio": "1" }, body };
  let response;
  try {
    response = await fetch(path, request);
  } catch {
    throw new Error("No connection. Is `uv run cv studio` still running?");
  }
  const answer = await response.json().catch(() => ({ error: "Something went wrong. Look in the terminal." }));
  if (!response.ok) throw new Error(answer.error ?? "Something went wrong. Refresh the page.");
  return answer;
}

/** Do something and show the result. With a key, it is AI work that may take a while. */
async function run(work, key, text) {
  message = "";
  if (key) { busy.set(key, text); show(); }
  try {
    await work();
  } catch (error) {
    message = error.message;
    cv = await call("/api/state").catch(() => cv);
  }
  if (key) busy.delete(key);
  show();
}

const change = (path, data) => run(async () => { cv = await call(path, data); });
const learn = (path, data) => run(async () => { know = await call(path, data); });

// --- The CV --------------------------------------------------------------------------------------

/** The open line: found by its text, or by its place when the text has changed. */
function openLine() {
  if (!selected) return undefined;
  const { text, start } = selected;
  const line = cv.lines.find(line => line.text === text && line.start === start)
    ?? cv.lines.find(line => line.text === text) ?? cv.lines.find(line => line.start === start);
  selected = line ? { text: line.text, start: line.start } : null;
  return line;
}

function select(line) {
  selected = line && { text: line.text, start: line.start };
  show();
  if (line) focusOn(`edit:${line.text}`);
}

const isUnsaved = line => (drafts.get(`edit:${line.text}`) ?? line.text) !== line.text;

function editor(line) {
  const key = `edit:${line.text}`;
  const box = field("textarea", key, line.text, { rows: 1, className: "current", ariaLabel: "The text of this line" });
  const save = () => {
    const text = box.value;
    drafts.delete(key);
    change("/api/change", { start: line.start, old: line.text, new: text });
  };
  const cancel = () => { drafts.delete(key); show(); };
  const buttons = el("div", { className: "row", hidden: !isUnsaved(line) }, button("Save", save, "main"), button("Cancel", cancel, "quiet"));
  box.addEventListener("input", () => { buttons.hidden = !isUnsaved(line); });
  box.onkeydown = event => {
    if (event.key === "Enter") { event.preventDefault(); if (isUnsaved(line)) save(); }
    if (event.key === "Escape") { drafts.delete(key); select(null); }
  };
  return [box, buttons];
}

function adder(line) {
  const key = `add:${line.text}`;
  const box = field("textarea", key, "", { ariaLabel: "New line", placeholder: "Write roughly what it should say; the AI can improve it after." });
  const kind = el("select", { ariaLabel: "Kind of line" }, [["bullet", "Bullet"], ["text", "Text"], ["section", "Section"],
    ["entry", "Employer, school or project"], ["role", "Role"]].map(([value, text]) => el("option", { value, textContent: text })));
  kind.style.width = "auto";
  const close = () => { editing.delete(key); drafts.delete(key); };
  const save = () => {
    const text = box.value, chosen = kind.value;
    if (!text.trim()) return;
    close();
    change("/api/add", { start: line.start, old: line.text, kind: chosen, text });
  };
  return el("div", { className: "card open" }, box,
    el("div", { className: "row" }, button("Add below", save, "main"), kind, button("Cancel", () => { close(); show(); })));
}

function tools(line) {
  const add = () => { editing.add(`add:${line.text}`); show(); focusOn(`add:${line.text}`); };
  const move = step => change("/api/move", { start: line.start, old: line.text, step });
  const remove = () => { selected = null; change("/api/change", { start: line.start, old: line.text, new: "" }); };
  return el("div", { className: "row tools" }, button("Move up", () => move(-1), "quiet"), button("Move down", () => move(1), "quiet"),
    button("Add a line below", add, "quiet"), button("Remove", remove, "quiet"),
    el("span", { className: "space" }), button("Close", () => select(null), "quiet"));
}

function optionButton(line, option) {
  const parts = compare(plain(line.text), plain(option.text)).filter(([kind]) => kind !== "cut");
  const size = kinds => parts.filter(([kind]) => kinds.includes(kind)).reduce((sum, [, words]) => sum + words.trim().length, 0);
  const alike = size(["same"]) > size(["new"]);  // marking every word of a new sentence helps nobody
  const text = parts.map(([kind, words]) => {
    const pieces = highlight(words, option.guesses, "mark");
    return kind === "new" && alike ? el("span", { className: "new" }, pieces) : pieces;
  });
  // A guess can run through a changed and an unchanged part; then it is only named below the text.
  const guesses = option.guesses.length ? el("small", {}, "Not in your knowledge base: ", el("mark", { textContent: option.guesses.join(" · ") })) : null;
  const reason = option.reason || option.by ? el("small", {}, option.reason, option.by ? el("span", { className: "by", textContent: ` ${option.by}` }) : null) : null;
  return el("button", { type: "button", className: "option",
    onclick: () => change("/api/change", { start: line.start, old: line.text, new: option.text, option: option.id }) },
    el("span", {}, text), reason, guesses);
}

function options(line) {
  const others = line.options.filter(option => option.text !== line.text);
  const latest = others.findLast(option => option.round)?.round;
  const fresh = others.filter(option => latest ? option.round === latest : true);
  const older = others.filter(option => !fresh.includes(option));
  return [fresh.map(option => optionButton(line, option)),
    older.length ? el("details", { data: { key: `older:${line.start}` } }, el("summary", { textContent: `Earlier wordings (${older.length})` }),
      older.map(option => optionButton(line, option))) : null];
}

/** Ask for options for one line. An empty request follows the tip. */
const suggest = (line, text) => run(async () => {
  cv = await call("/api/suggest", { start: line.start, old: line.text, ask: text });
}, `ask:${line.text}`, "Writing new options…");

const isHeading = line => ["section", "entry", "role", "name"].includes(line.kind);
const hasTip = line => line.tip && !line.contact && !isHeading(line);

/** Ask for options for every line with a tip, one by one, so what Claude has read is reused. */
async function followTips() {
  busy.set("tips", "Following the tips…");
  for (const line of cv.lines.filter(hasTip)) {
    await suggest(line, "");
    if (message) break;
  }
  busy.delete("tips");
  show();
}

function review({ impression, requirements, by }) {
  const tips = cv.lines.filter(hasTip).length;
  const names = { strong: "Strong", partly: "Partly", missing: "Missing" };
  const title = cv.vacancy ? "How you match this vacancy" : "What a recruiter sees";
  return el("details", { className: "card", open: reviewOpen, ontoggle: event => { reviewOpen = event.target.open; } },
    el("summary", {}, title, by ? el("span", { className: "badge", textContent: `by ${by}` }) : null), el("p", { className: "current", textContent: impression }),
    requirements.length ? el("ul", { className: "asked" }, requirements.map(({ requirement, match, explanation }) => el("li", {},
      el("span", { className: `match ${match}`, textContent: names[match] }), el("span", {}, requirement, el("small", { textContent: explanation }))))) : null,
    tips ? el("div", { className: "row" }, button(tips === 1 ? "Write options for the tip" : `Write options for all ${tips} tips`, followTips, "main",
      { disabled: busy.size > 0 || !cv.ai })) : null);
}

function asker(line) {
  const key = `ask:${line.text}`;
  const box = field("input", key, "", { ariaLabel: "What should change?",
    placeholder: line.tip ? "Empty means: follow the tip" : "What should change? Or leave this empty" });
  const working = busy.has(key);
  const ask = () => {
    const text = box.value;
    drafts.delete(key);
    suggest(line, text);
  };
  box.onkeydown = event => { if (event.key === "Enter" && !working) ask(); };
  const said = line.asks.length ? el("p", { className: "hint", textContent: `You asked: ${line.asks.join(" → ")}` }) : null;
  return [said, el("div", { className: "row" }, box, button(working ? "Writing…" : "Suggest", ask, "", { disabled: working || !cv.ai }))];
}

function toCheck(line) {
  if (!line.unsure.length) return null;
  const done = remember => run(async () => {
    cv = await call("/api/confirm", { start: line.start, old: line.text, remember });
    know = await call("/api/knowledge");
  });
  return el("div", { className: "check-this" }, el("p", {}, "Is this true? ", el("strong", { textContent: line.unsure.join(" · ") })),
    el("div", { className: "row" }, button("Yes, remember it", () => done(true)), button("Yes", () => done(false)),
      button("No, let me edit", () => focusOn(`edit:${line.text}`))));
}

/** What waits for you at a line that is not open. */
function chips(line) {
  const picked = line.options.some(option => option.text === line.text);
  const latest = line.options.findLast(option => option.round)?.round;
  const count = picked ? 0 : line.options.filter(option => latest && option.round === latest).length;
  const found = [busy.has(`ask:${line.text}`) && ["Writing…"], isUnsaved(line) && ["Not saved", "warn"],
    line.unsure.length && ["Is this true?", "warn"], count ? [`${count} options`] : line.tip && ["Tip"]];
  return found.filter(Boolean).map(([textContent, kind = ""]) => el("span", { className: `chip ${kind}`, textContent }));
}

function closedLine(line) {
  const [text, side] = line.text.split("||");
  return el("button", { type: "button", className: `line ${line.kind}`, title: "Click to change this line", onclick: () => select(line), data: { key: `line:${line.start}` } },
    el("span", { className: "words" }, highlight(plain(text).trim(), line.unsure, "mark")), chips(line),
    side ? el("span", { className: "side", textContent: plain(side).trim() }) : null);
}

function lineCard(line, open) {
  if (line !== open) return closedLine(line);
  const canAsk = !line.contact && !isHeading(line);
  return [el("div", { className: "card open" }, editor(line),
    line.contact ? el("p", { className: "hint", textContent: "Your name and contact details are never sent to the AI." }) : null,
    line.tip ? el("p", { className: "tip", textContent: line.tip }) : null, toCheck(line),
    canAsk ? asker(line) : null, options(line), tools(line)),
    editing.has(`add:${line.text}`) ? adder(line) : null];
}

function showCv() {
  const open = openLine();
  redraw($("lines"), cv.lines.map(line => lineCard(line, open)));
  $("impression").hidden = !cv.review.impression;
  redraw($("impression"), review(cv.review));
  $("which").replaceChildren(el("option", { value: "", textContent: "General CV" }),
    ...Object.entries(cv.vacancies).map(([value, textContent]) => el("option", { value, textContent })));
  $("which").value = cv.vacancy;
  $("review").textContent = cv.vacancy ? "Compare with vacancy" : "Review my CV";
  if ($("pages").dataset.version !== String(cv.version)) {
    $("pages").dataset.version = cv.version;
    $("pages").replaceChildren(...Array.from({ length: cv.pages }, (_, page) =>
      el("img", { src: `/page/${page}.png?${cv.version}`, alt: `Page ${page + 1} of your CV` })));
  }
}

// --- The knowledge base --------------------------------------------------------------------------

function cardFields(key, card) {
  const title = field("input", `${key}:title`, card.title, { placeholder: "Title", ariaLabel: "Title" });
  const when = field("input", `${key}:when`, card.when, { placeholder: "When, such as: since March 2025", ariaLabel: "When" });
  const kind = field("select", `${key}:kind`, "", { ariaLabel: "Kind" });
  kind.append(...Object.entries(know.kinds).map(([value, textContent]) => el("option", { value, textContent })));
  kind.value = drafts.get(`${key}:kind`) ?? card.kind;
  const body = field("textarea", `${key}:body`, card.body, { rows: 6, placeholder: "What happened, in your own words", ariaLabel: "Text" });
  const read = () => ({ title: title.value, when: when.value, kind: kind.value, body: body.value });
  return [el("div", { className: "fields" }, title, el("div", { className: "row" }, kind, when), body), read];
}

function closeForm(key) {
  editing.delete(key);
  for (const name of ["title", "when", "kind", "body", "private"]) drafts.delete(`${key}:${name}`);
}

function cardForm(card) {
  const key = `card:${card.id}`;
  const [fields, read] = cardFields(key, card);
  const secret = el("input", { type: "checkbox", checked: drafts.get(`${key}:private`) ?? card.private });
  secret.onchange = () => drafts.set(`${key}:private`, secret.checked);
  const save = () => run(async () => {
    know = await call("/api/card", { ...read(), private: secret.checked, card: card.id });
    closeForm(key);
  });
  const remove = () => { closeForm(key); learn("/api/card/delete", { card: card.id }); };
  return el("div", { className: "card open" }, fields,
    el("div", { className: "row" }, el("label", { className: "check" }, secret, "Private: never send this to an AI")),
    el("div", { className: "row" }, button("Save", save, "main"), button("Cancel", () => { closeForm(key); show(); }),
      card.id ? button("Delete", remove, "quiet") : null));
}

function showCards() {
  const wanted = $("search").value.trim().toLowerCase();
  const cards = know.cards.filter(card => `${card.title} ${card.when} ${card.body}`.toLowerCase().includes(wanted));
  const list = Object.entries(know.kinds).map(([kind, title]) => {
    const some = cards.filter(card => card.kind === kind);
    return some.length ? [el("h3", { textContent: title }), some.map(card => editing.has(`card:${card.id}`) ? cardForm(card)
      : el("details", { className: "item", data: { key: `card:${card.id}` }, open: Boolean(wanted) },
        el("summary", {}, card.title, el("span", { className: "badge", textContent: [card.private && "private", card.when].filter(Boolean).join(" · ") })),
        el("div", { className: "body", textContent: card.body }),
        el("div", { className: "row" }, button("Edit", () => { editing.add(`card:${card.id}`); show(); }))))] : null;
  });
  const empty = know.cards.length ? "Nothing found." : "Still empty. Tell something above, or add an old CV.";
  redraw($("cards"), editing.has("card:") ? cardForm({ id: "", title: "", when: "", kind: "work", body: "", private: false }) : null,
    list, cards.length ? null : el("p", { className: "hint", textContent: empty }));
}

function proposal(note, change, position) {
  const key = `change:${note.id}:${change.title}`;
  const finish = async data => { know = await call("/api/note/accept", { note: note.id, position, ...data }); closeForm(key); };
  const what = el("p", {}, el("strong", { textContent: change.card ? `Update “${change.title}”` : `New card “${change.title}”` }), ` ${change.summary}`);
  if (editing.has(key)) {
    const [fields, read] = cardFields(key, change);
    return el("div", { className: "change" }, what, fields, el("div", { className: "row" },
      button("Save this", () => run(() => finish(read())), "main"), button("Cancel", () => { closeForm(key); show(); })));
  }
  const { title, kind, when, body } = change;
  const tags = { new: "ins", cut: "del" };
  const text = compare(change.before, body).map(([part, words]) => change.before && tags[part] ? el(tags[part], { textContent: words }) : words);
  return el("div", { className: "change" }, what, el("div", { className: "body" }, text), el("div", { className: "row" },
    button("Accept", () => run(() => finish({ title, kind, when, body })), "main"),
    button("Edit", () => { editing.add(key); show(); }), button("Skip", () => learn("/api/note/skip", { note: note.id, position }))));
}

const sort = id => run(async () => { know = await call("/api/note/sort", { note: id }); }, `sort:${id}`, "Sorting your note…");

/** Save a note, and let the AI sort it when there is one. */
async function addNote(send) {
  let added = "";
  await run(async () => { know = await send(); added = know.added; }, "add", "Saving…");
  if (added && cv.ai) sort(added);
  return Boolean(added);
}

function answerBox(key, question, source) {
  const box = field("textarea", key, "", { rows: 2, placeholder: "Your answer", ariaLabel: question });
  const close = () => { drafts.delete(key); questions = questions.filter(other => other.question !== question); show(); };
  const save = async () => {
    const text = `Question: ${question}\nAnswer: ${box.value}`;
    if (box.value.trim() && await addNote(() => call("/api/note", { text, source }))) close();
  };
  const asked = questions.some(other => other.question === question);
  return el("div", {}, box, el("div", { className: "row" }, button("Save answer", save), asked ? button("Not now", close, "quiet") : null));
}

function noteCard(note) {
  const working = busy.has(`sort:${note.id}`);
  const short = note.text.length > 260 ? `${note.text.slice(0, 260)}…` : note.text;
  const nothing = note.sorted && !note.changes.length && !note.questions.length;
  return el("div", { className: "card note" },
    el("p", {}, el("strong", { textContent: note.source === "typed" ? "Your note" : `From ${note.source}` })),
    el("div", { className: "body", textContent: note.sorted ? short : note.text }),
    note.changes.map((change, position) => proposal(note, change, position)),
    note.changes.length ? null : note.questions.map((question, position) => el("div", { className: "change" }, el("p", { textContent: question }),
      answerBox(`answer:${note.id}:${position}`, question, "interview"))),
    nothing ? el("p", { className: "hint", textContent: "The AI found nothing new in this note." }) : null,
    el("div", { className: "row" },
      note.changes.length ? null : button(working ? "Sorting…" : note.sorted ? "Sort again" : "Sort with AI", () => sort(note.id), "", { disabled: working || !cv.ai }),
      button(note.sorted ? "Done with this note" : "Put away", () => learn("/api/note/finish", { note: note.id }), "quiet")));
}

function showKnowledge() {
  redraw($("questions"), questions.map(({ question, why }) => el("div", { className: "card" }, el("p", { className: "current" }, el("strong", { textContent: question })),
    el("p", { className: "hint", textContent: why }), answerBox(`question:${question}`, question, "interview"))));
  redraw($("notes"), know.notes.map(noteCard));
  showCards();
}

// --- Settings ------------------------------------------------------------------------------------

/** Change a setting. The other screens show who is writing and what it costs, so they follow. */
const set = (path, data, key, text) => run(async () => { setup = await call(path, data); cv = await call("/api/state"); }, key, text);

function price({ cents }, provider) {
  if (provider.id === "plan") return "";
  return cents < 1 ? " (less than 1 cent)" : ` (about ${Math.round(cents)} ${Math.round(cents) === 1 ? "cent" : "cents"})`;
}

function jobRow(job) {
  const choice = el("select", { ariaLabel: `Who ${job.title.toLowerCase()}`, data: { key: `job:${job.id}` } },
    setup.providers.filter(provider => provider.available).map(provider => el("optgroup", { label: provider.name },
      provider.models.map(model => el("option", { value: model.key, textContent: model.label + price(model, provider) })))));
  choice.value = job.model ?? "";
  choice.disabled = !job.model;
  choice.onchange = () => set("/api/settings/model", { job: job.id, model: choice.value });
  return el("div", { className: "job" }, el("div", {}, el("p", {}, el("strong", { textContent: job.title })), el("p", { className: "hint", textContent: job.text })), choice);
}

function keyCard(provider) {
  const { id, name, available, keyPage } = provider;
  const title = el("p", { className: "current" }, el("strong", { textContent: name }), available ? el("span", { className: "badge", textContent: keyPage ? "key saved" : "ready" }) : null);
  if (!keyPage) return available ? el("div", { className: "card" }, title, el("p", { className: "hint",
    textContent: "Works through Claude Code on this computer, without a key. It counts towards the limits of your plan." })) : null;
  const key = `key:${id}`, checking = busy.has(key);
  const save = value => { drafts.delete(key); editing.delete(key); set("/api/settings/key", { provider: id, key: value }, key, "Checking your key…"); };
  if (available && !editing.has(key)) return el("div", { className: "card" }, title, el("div", { className: "row" },
    button("Replace", () => { editing.add(key); show(); focusOn(key); }), button("Remove", () => save(""), "quiet")));
  // A normal text field that hides its text: the browser would offer to keep a password.
  const box = field("input", key, "", { className: "secret", placeholder: "Paste your key", ariaLabel: `API key for ${name}`, autocomplete: "off", spellcheck: false });
  const send = () => box.value.trim() && save(box.value);
  box.onkeydown = event => { if (event.key === "Enter") send(); };
  return el("div", { className: "card" }, title, el("div", { className: "row" }, box, button(checking ? "Checking…" : "Save", send, "main", { disabled: checking }),
    available ? button("Cancel", () => { drafts.delete(key); editing.delete(key); show(); }, "quiet") : null),
    el("p", { className: "hint" }, el("a", { href: keyPage, target: "_blank", rel: "noreferrer", textContent: "Get a key" }),
      id === "google" ? ". Turn on billing there: without it, Google may use your text to improve its products." : ""));
}

function showSettings() {
  redraw($("jobs"), setup.jobs.map(jobRow));
  redraw($("keys"), setup.providers.map(keyCard));
  const amount = field("input", "limit", setup.limit, { type: "number", min: 0, step: 1, ariaLabel: "Monthly limit in dollars" });
  amount.onchange = () => { const dollars = Number(amount.value); drafts.delete("limit"); set("/api/settings/limit", { dollars }); };
  redraw($("limit"), el("div", { className: "row" }, "Stop the AI when it has cost $", amount, "in a month."),
    el("p", { className: "hint", textContent: `So far: $${cv.costs.dollars.toFixed(2)}. This is an estimate; the website of the AI company has the exact amount.` }));
}

// --- The whole page ------------------------------------------------------------------------------

function show() {
  if (!cv || !know || !setup) { $("status").textContent = message || "Loading…"; return; }
  showCv();
  showKnowledge();
  showSettings();
  const working = [...new Set(busy.values())].join(" ");
  const quiet = cv.ai ? "Saved" : "Saved. The AI is off: add a key in Settings.";
  const warnings = [message, ...cv.warnings].filter(Boolean);
  $("status").textContent = working || warnings.join(" · ") || quiet;
  $("status").className = !working && warnings.length ? "warn" : "";
  $("to-career").textContent = know.notes.length ? `My career (${know.notes.length} to sort)` : "My career";
  const { questions: count, dollars, limit } = cv.costs;
  $("costs").textContent = cv.ai === "plan" ? "AI on your Claude plan" : count ? `AI this month: $${dollars.toFixed(2)} of $${limit}` : "";
  $("costs").title = `${count} questions to Claude`;
  $("undo").disabled = !cv.canUndo;
  $("review").disabled = !cv.ai || busy.has("review");
  $("ask-me").disabled = !cv.ai || busy.has("interview");
  $("composer").querySelector(".main").textContent = cv.ai ? "Save and sort" : "Save";
  $("phone").textContent = cv.phone ? `On your phone: ${cv.phone}` : "To talk from your phone, start with: uv run cv studio --phone";
}

function focusOn(key) {
  const node = [...document.querySelectorAll("textarea[data-key], input[data-key]")].find(node => node.dataset.key === key);
  node?.focus();
  node?.setSelectionRange?.(node.value.length, node.value.length);
}

function view(name) {
  document.body.dataset.view = name;
  for (const one of ["cv", "career", "settings"]) $(`to-${one}`).ariaCurrent = one === name ? "page" : null;
}

$("to-cv").onclick = () => view("cv");
$("to-career").onclick = () => view("career");
$("to-settings").onclick = () => view("settings");
$("undo").onclick = () => change("/api/undo", {});
$("which").onchange = () => { selected = null; reviewOpen = false; change("/api/open", { vacancy: $("which").value }); };
$("new-vacancy").onclick = () => { $("vacancy").hidden = false; $("job").focus(); };
$("no-vacancy").onclick = () => { $("vacancy").hidden = true; };
$("vacancy").onsubmit = async event => {
  event.preventDefault();
  selected = null;
  await change("/api/vacancy", { title: $("job").value, text: $("job-text").value });
  if (message) return;
  $("vacancy").reset();
  $("vacancy").hidden = true;
};
$("review").onclick = () => run(async () => { cv = await call("/api/review", {}); reviewOpen = true; }, "review", "Reading your CV as a recruiter…");
$("ask-me").onclick = () => run(async () => { ({ questions } = await call("/api/interview", {})); }, "interview", "Thinking of good questions…");
$("new-card").onclick = () => { editing.add("card:"); show(); focusOn("card::title"); };
$("search").oninput = () => showCards();
$("composer").onsubmit = async event => {
  event.preventDefault();
  const text = $("thought").value;
  if (text.trim() && await addNote(() => call("/api/note", { text }))) $("thought").value = "";
};
$("file").onchange = () => {
  const [file] = $("file").files;
  $("file").value = "";
  if (file) addNote(() => call(`/api/file?name=${encodeURIComponent(file.name)}`, file, {}));
};

/** Notes from the phone and edits in other programs show up by themselves. */
async function refresh() {
  if (busy.size) return;
  try {
    const found = [await call("/api/state"), await call("/api/knowledge"), await call("/api/settings")];
    if (busy.size || (cv && JSON.stringify(found) === JSON.stringify([cv, know, setup]))) return;
    [cv, know, setup] = found;
    show();
  } catch (error) {
    $("status").textContent = error.message;
    $("status").className = "warn";
  }
}

view("cv");
refresh();
setInterval(() => document.hidden || refresh(), 5000);
