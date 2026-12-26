// Keys, models and the monthly limit.

import { $, app, busy, button, call, download, drafts, editing, el, field, focusOn, hint, onShow, redraw, row, run, show } from "./core.js";

/** Change a setting. The other screens show who is writing and what it costs, so they follow. */
const set = (path, data, key, text) => run(async () => { app.setup = await call(path, data); app.cv = await call("/api/state"); return { text: "Saved" }; }, key, text);

function price({ cents }, provider) {
  if (provider.id === "plan") return "";
  return cents < 1 ? " (less than 1 cent)" : ` (about ${Math.round(cents)} ${Math.round(cents) === 1 ? "cent" : "cents"})`;
}

function jobRow(job) {
  const choice = el("select", { ariaLabel: `Who ${job.title.toLowerCase()}`, data: { key: `job:${job.id}` } },
    app.setup.providers.filter(provider => provider.available).map(provider => el("optgroup", { label: provider.name },
      provider.models.map(model => el("option", { value: model.key, textContent: model.label + price(model, provider) })))));
  choice.value = job.model ?? "";
  choice.disabled = !job.model;
  choice.onchange = () => set("/api/settings/model", { job: job.id, model: choice.value });
  return el("div", { className: "line job" }, el("div", {}, el("p", {}, el("strong", { textContent: job.title })), el("p", { className: "hint", textContent: job.text })), choice);
}

/** One company per row. The field for a key opens when you ask for it. */
function keyRow(provider) {
  const { id, name, available, keyPage } = provider;
  const key = `key:${id}`, checking = busy.has(key), isOpen = editing.has(key);
  if (!keyPage && !available) return null;
  const open = () => { editing.add(key); show(); focusOn(key); };
  const save = value => { drafts.delete(key); editing.delete(key); set("/api/settings/key", { provider: id, key: value }, key, "Checking your key…"); };
  const status = el("span", { className: `state${available ? " ready" : ""}`, textContent: checking ? "Checking…" : available ? "Ready" : "No key" });
  const buttons = !keyPage || isOpen ? null : available
    ? [button("Replace", open, "quiet"), button("Remove", () => save(""), "quiet danger")] : button("Add a key", open);
  return el("div", { className: "line" }, el("div", {}, el("strong", { textContent: name }),
    keyPage ? null : el("small", { textContent: "Works through Claude Code on this computer, without a key. It counts towards the limits of your plan." })),
  status, buttons, isOpen ? keyField(provider, key, save) : null);
}

function keyField({ id, name, keyPage }, key, save) {
  // A normal text field that hides its text: the browser would offer to keep a password.
  const box = field("input", key, "", { className: "secret", placeholder: "Paste your key", ariaLabel: `API key for ${name}`, autocomplete: "off", spellcheck: false });
  const send = () => box.value.trim() && save(box.value);
  box.onkeydown = event => { if (event.key === "Enter") send(); };
  return el("div", { className: "wide" }, row(box, button("Save", send, "main"),
    button("Cancel", () => { drafts.delete(key); editing.delete(key); show(); }, "quiet")),
    el("p", { className: "hint" }, el("a", { href: keyPage, target: "_blank", rel: "noreferrer", textContent: `Get a key for ${name}` }),
      id === "google" ? ". Turn on billing there: without it, Google may use your text to improve its products." : ""));
}

const day = date => new Date(date).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" });

function backupView() {
  const file = el("input", { type: "file", accept: ".zip", hidden: true });
  file.onchange = () => {
    const [chosen] = file.files;
    if (chosen) run(async () => {
      app.cv = await call("/api/backup/restore", chosen, {});
      app.know = await call("/api/knowledge");
      app.selected = null;
      return { text: "The backup has been put back" };
    }, "restore", "Putting your backup back…");
  };
  const save = () => run(async () => { await download("/api/backup", { method: "POST" }); app.cv = await call("/api/state"); }, "backup", "Making your backup…");
  return [el("p", {}, app.cv.lastBackup ? `You made the last backup on ${day(app.cv.lastBackup)}.` : "You have not made a backup yet."),
    row(button("Save a backup", save, "main"), button("Put a backup back", () => file.click()), file),
    hint("The file has everything in it, including your private cards and your photo, so keep it in a place that only you can open. Your API keys are not in it."),
    hint("If you put a backup back, your files get the text from the backup. The app first saves what you have now in the folder personal/backups.")];
}

const THEMES = { "": "Same as Windows or macOS", light: "Light", dark: "Dark" };
function themeView() {
  const now = document.documentElement.style.colorScheme;
  const choose = theme => { localStorage.setItem("cv-builder:theme", theme); document.documentElement.style.colorScheme = theme; show(); };
  return row(Object.entries(THEMES).map(([theme, name]) =>
    button(name, () => choose(theme), "choice", { ariaPressed: String(theme === now), data: { key: `theme:${theme}` } })));
}

onShow(() => {
  redraw($("theme"), themeView());
  redraw($("backup"), backupView());
  redraw($("jobs"), app.setup.jobs.map(jobRow));
  const providers = app.setup.providers;
  redraw($("keys"), [...providers.filter(({ available }) => available), ...providers.filter(({ available }) => !available)].map(keyRow));
  const { questions, dollars, limit } = app.cv.costs;
  const amount = field("input", "limit", app.setup.limit, { type: "number", min: 0, step: 1, ariaLabel: "Monthly limit in dollars" });
  amount.onchange = () => { drafts.delete("limit"); set("/api/settings/limit", { dollars: Number(amount.value) }); };
  redraw($("limit"), el("div", { className: "row" }, "Stop the AI when it has cost $", amount, "in a month."),
    hint(`So far: $${dollars.toFixed(2)}. This is an estimate; the website of the AI company has the exact amount.`));
  $("costs").textContent = app.cv.ai === "plan" ? "AI on your Claude plan" : app.cv.ai ? `AI: $${dollars.toFixed(2)} of $${limit}` : "AI is off";
  $("costs").title = `${questions} questions this month`;
});
