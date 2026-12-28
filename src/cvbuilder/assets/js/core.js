// What every screen uses: building elements, talking to the server and drawing the page again.

export const $ = id => document.getElementById(id);
export const busy = new Map();      // what the AI is working on, with a text for the status line

/** Something that the browser remembers on this computer, also when the window closes. */
export function recall(name) {
  try { return JSON.parse(localStorage.getItem(`cv-builder:${name}`)) ?? []; } catch { return []; }
}
export function remember(name, list) {
  try { localStorage.setItem(`cv-builder:${name}`, JSON.stringify(list)); } catch { /* then it lasts until the window closes */ }
}
const isKey = name => name.startsWith("key:");  // an API key is only ever written to .env

class Drafts extends Map {
  set(name, text) { super.set(name, text); this.keep(); return this; }
  delete(name) { const had = super.delete(name); this.keep(); return had; }
  keep() { remember("drafts", [...this].filter(([name]) => !isKey(name))); }
}
class Forms extends Set {
  add(name) { super.add(name); this.keep(); return this; }
  delete(name) { const had = super.delete(name); this.keep(); return had; }
  keep() { remember("forms", [...this].filter(name => !isKey(name))); }
}
export const drafts = new Drafts(recall("drafts"));   // text in fields that is not saved yet
export const editing = new Forms(recall("forms"));    // forms that are open
/** The last answers of the server, and what is open on the page. */
export const app = { cv: null, know: null, setup: null, selected: null, message: "", notice: null };

const screens = [];
/** Every screen gives a function that draws it. */
export const onShow = draw => screens.push(draw);
export function show() {
  if (app.cv && app.know && app.setup) for (const draw of screens) draw();
  showStatus();
}

// --- Building blocks -----------------------------------------------------------------------------

export function el(tag, props = {}, ...children) {
  const { data, ...rest } = props;
  const node = Object.assign(document.createElement(tag), rest);
  Object.assign(node.dataset, data);
  node.append(...children.flat(Infinity).filter(child => child !== null && child !== undefined && child !== false));
  return node;
}

export const button = (text, onclick, className = "", more = {}) =>
  el("button", { type: "button", textContent: text, onclick, className, ...more });
const ICONS = {
  close: "M6 6l12 12M18 6L6 18", up: "M12 19V5M6 11l6-6 6 6", down: "M12 5v14M6 13l6 6 6-6", add: "M12 5v14M5 12h14",
  remove: "M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13M10 11v5M14 11v5",
  link: "M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1",
};
export function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.innerHTML = `<path d="${ICONS[name]}"/>`;
  return svg;
}
/** A button with a small picture. The label is for screen readers, and shows when you point at it. */
export const iconButton = (name, label, onclick, className = "") =>
  el("button", { type: "button", title: label, ariaLabel: label, onclick, className: `icon ${className}` }, icon(name));

const opened = new Set();
export const openGroup = key => opened.add(key);
/** A row with a title and a number. Click it to see what is in it; it stays open after a refresh. */
export function group(key, title, count, ...children) {
  const node = el("details", { className: "group", open: opened.has(key) },
    el("summary", { data: { key: `group:${key}` } }, el("span", { textContent: title }), count ? el("span", { className: "number", textContent: count }) : null),
    el("div", { className: "inside" }, children));
  node.addEventListener("toggle", () => { if (node.isConnected) opened[node.open ? "add" : "delete"](key); });
  return node;
}

/** A vacancy is called “job, employer”. The job can have a comma in it too. */
export function jobAndEmployer(title) {
  const comma = title.lastIndexOf(", ");
  return comma < 0 ? [title, ""] : [title.slice(0, comma), title.slice(comma + 2)];
}

/** How well someone matches a vacancy: a bar with a part for every answer, and the same in words. */
export function matchBar(matches) {
  const some = Object.entries(matches).filter(([, count]) => count);
  if (!some.length) return null;
  return el("div", { className: "matches" }, el("div", { className: "bar-parts", ariaHidden: "true" }, some.map(([name, count]) => {
    const part = el("i", { className: name });
    part.style.flexGrow = count;
    return part;
  })), el("small", { textContent: some.map(([name, count]) => `${count} ${name}`).join(", ") }));
}

export const hint = textContent => el("p", { className: "hint", textContent });
export const row = (...children) => el("div", { className: "row" }, children);

/** A field that keeps its text and the cursor when the page is refreshed. */
export function field(tag, key, value, props = {}) {
  const node = el(tag, { ...props, value: drafts.get(key) ?? value, data: { key } });
  node.addEventListener("input", () => node.value === value ? drafts.delete(key) : drafts.set(key, node.value));
  return node;
}

/** The same for a field that is always on the page. */
export function keepText(node) {
  const { key } = node.dataset;
  node.value = drafts.get(key) ?? "";
  node.addEventListener("input", () => node.value ? drafts.set(key, node.value) : drafts.delete(key));
}
export function clearText(node) {
  node.value = "";
  drafts.delete(node.dataset.key);
}

/** Draw a part of the page again, with the focus where it was. */
export function redraw(parent, ...children) {
  const active = parent.contains(document.activeElement) ? document.activeElement : null;
  const { key } = active?.dataset ?? {};
  const range = key && active.selectionStart !== undefined ? [active.selectionStart, active.selectionEnd] : null;
  const open = new Set([...parent.querySelectorAll("details[open][data-key]")].map(node => node.dataset.key));
  parent.replaceChildren(...children.flat(Infinity).filter(Boolean));
  for (const node of parent.querySelectorAll("details[data-key]")) node.open ||= open.has(node.dataset.key);
  if (!key) return;
  const again = [...parent.querySelectorAll("[data-key]")].find(node => node.dataset.key === key);
  again?.focus({ preventScroll: true });
  if (range?.[0] != null && again?.setSelectionRange) again.setSelectionRange(...range);
}

export function focusOn(key) {
  const node = [...document.querySelectorAll("textarea[data-key], input[data-key]")].find(node => node.dataset.key === key);
  node?.focus();
  node?.setSelectionRange?.(node.value.length, node.value.length);
}

export const plain = text => text.replace(/\*+/g, "").replace(/\[(.+?)\]\(.+?\)/g, "$1").replace(/\s*\|\|\s*/, "  ·  ");

/** Text with the parts that match one of the pieces inside a tag. */
export function highlight(text, pieces, tag) {
  const found = pieces.map(plain).filter(piece => piece && text.includes(piece)).sort((a, b) => b.length - a.length);
  if (!found.length) return [text];
  const pattern = new RegExp(`(${found.map(p => p.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`);
  return text.split(pattern).filter(Boolean).map(part => found.includes(part) ? el(tag, { textContent: part }) : part);
}

/** What the AI wrote without a source, in words: the colour alone is not enough. */
export const guessed = (guesses, checked = true) => [guesses.length
  ? el("small", {}, "Not in your cards: ", el("mark", { textContent: guesses.join(" · ") })) : null,
checked ? null : el("small", { textContent: "The second check did not work, so read this one carefully." })];

/** The cards that a text is based on. Click one to read it. The key is that of the text. */
export const sourced = (cards = [], key = "") => cards.map(id => app.know.cards.find(card => card.id === id)).filter(Boolean)
  .map(card => el("details", { className: "source", data: { key: `source:${key}:${card.id}` } },
    el("summary", { textContent: `From your card “${card.title}”` }), el("div", { className: "body", textContent: card.body })));

/** Compare two texts word by word. Returns [kind, words] with kind "same", "new" or "cut". */
export function compare(before, after) {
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

export async function call(path, data, headers = { "Content-Type": "application/json" }) {
  const body = data instanceof Blob ? data : JSON.stringify(data);
  const request = data === undefined ? {} : { method: "POST", headers: { ...headers, "X-CV-Studio": "1" }, body };
  let response;
  try {
    response = await fetch(path, request);
  } catch {
    throw new Error("No connection. Is CV Builder still running?");
  }
  const answer = await response.json().catch(() => ({ error: "Something went wrong. Look in the terminal or in personal/studio.log." }));
  if (!response.ok) throw new Error(answer.error ?? "Something went wrong. Refresh the page.");
  return answer;
}

/** Save a file that the server makes. */
export async function download(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { "X-CV-Studio": "1" } });
  if (!response.ok) throw new Error((await response.json().catch(() => ({}))).error ?? "The file could not be made.");
  const named = response.headers.get("Content-Disposition")?.split("filename*=UTF-8''")[1];
  const name = response.headers.get("X-File-Name") ?? decodeURIComponent(named ?? "CV.docx");
  const link = el("a", { href: URL.createObjectURL(await response.blob()), download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
}

const NOTICE = 8000;  // milliseconds
let noticeTimer;
/** Say for a moment what happened, with a way back when there is one: { text, undo }. Other buttons go in `actions`. */
function tell(notice) {
  clearTimeout(noticeTimer);
  app.notice = notice;
  if (notice) noticeTimer = setTimeout(() => { app.notice = null; showStatus(); }, NOTICE);
}

/**
 * Do something and show the result. With a key, it is AI work that may take a while.
 * The work can give back what to say when it is done.
 */
export async function run(work, key, text) {
  app.message = "";
  tell(null);
  if (key) { busy.set(key, text); show(); }
  try {
    const notice = await work();
    if (notice) tell(notice);
  } catch (error) {
    app.message = error.message;
    app.cv = await call("/api/state").catch(() => app.cv);
  }
  if (key) busy.delete(key);
  show();
}

export const change = (path, data, notice) => run(async () => { app.cv = await call(path, data); return notice; });
/** What to say after a change to the CV, which Undo can take back. */
export const undoable = text => ({ text, undo: () => change("/api/undo", {}) });
export const learn = (path, data) => run(async () => { app.know = await call(path, data); });

let shown;  // so a refresh does not take the focus from a button in it
function showStatus() {
  const working = [...new Set(busy.values())].join(" ");
  const { notice } = app, now = notice ?? (working || app.message);
  if (now === shown) return;
  shown = now;
  $("status").hidden = !now;
  $("status").className = notice ? "" : working ? "working" : "warn";
  const actions = notice ? [...(notice.undo ? [["Undo", notice.undo]] : []), ...(notice.actions ?? [])]
    : !working && now ? [["OK", () => { app.message = ""; show(); }]] : [];
  $("status").replaceChildren(notice?.text ?? now, ...actions.map(([label, work]) => button(label, work, "quiet")));
}

export function view(name) {
  document.body.dataset.view = name;
  for (const one of ["cv", "vacancies", "career", "settings"]) $(`to-${one}`).ariaCurrent = one === name ? "page" : null;
}
