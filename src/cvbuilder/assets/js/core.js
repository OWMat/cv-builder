// What every screen uses: building elements, talking to the server and drawing the page again.

export const $ = id => document.getElementById(id);
export const busy = new Map();      // what the AI is working on, with a text for the status line
export const drafts = new Map();    // text in fields that is not saved yet, so a refresh never loses it
export const editing = new Set();   // forms that are open
/** The last answers of the server, and what is open on the page. */
export const app = { cv: null, know: null, setup: null, selected: null, message: "" };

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
export const hint = textContent => el("p", { className: "hint", textContent });
export const row = (...children) => el("div", { className: "row" }, children);

/** A field that keeps its text and the cursor when the page is refreshed. */
export function field(tag, key, value, props = {}) {
  const node = el(tag, { ...props, value: drafts.get(key) ?? value, data: { key } });
  node.addEventListener("input", () => drafts.set(key, node.value));
  return node;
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
export const guessed = guesses => guesses.length
  ? el("small", {}, "Not in your cards: ", el("mark", { textContent: guesses.join(" · ") })) : null;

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

/** Do something and show the result. With a key, it is AI work that may take a while. */
export async function run(work, key, text) {
  app.message = "";
  if (key) { busy.set(key, text); show(); }
  try {
    await work();
  } catch (error) {
    app.message = error.message;
    app.cv = await call("/api/state").catch(() => app.cv);
  }
  if (key) busy.delete(key);
  show();
}

export const change = (path, data) => run(async () => { app.cv = await call(path, data); });
export const learn = (path, data) => run(async () => { app.know = await call(path, data); });

function showStatus() {
  const working = [...new Set(busy.values())].join(" ");
  const text = working || app.message;
  $("status").hidden = !text;
  $("status").className = working ? "working" : "warn";
  $("status").replaceChildren(text ?? "", ...(working || !text ? [] : [button("OK", () => { app.message = ""; show(); }, "quiet")]));
}

export function view(name) {
  document.body.dataset.view = name;
  for (const one of ["cv", "vacancies", "career", "settings"]) $(`to-${one}`).ariaCurrent = one === name ? "page" : null;
}
