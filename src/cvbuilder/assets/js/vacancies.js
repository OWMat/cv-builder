// The list of vacancies: how far each application is.

import { $, app, button, call, change, clearText, drafts, editing, el, field, focusOn, group, hint, iconButton, jobAndEmployer, keepText, matchBar, onShow, redraw, row, run, show, view } from "./core.js";

const open = async vacancy => {
  app.selected = null;
  await change("/api/open", { vacancy });
  if (!app.message) view("cv");
};

const remove = (vacancy, title) => run(async () => {
  app.cv = await call("/api/vacancy/delete", { vacancy });
  const { deleted } = app.cv;
  return { text: `“${title}” removed`, undo: () => change("/api/vacancy/restore", { deleted, vacancy }) };
});

const move = (vacancy, status) => change("/api/vacancy/status", { vacancy, status });

const shortDate = day => new Date(`${day}T00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short" });
const today = () => new Date().toLocaleDateString("sv");  // Sweden writes a date as 2026-12-31
const isDue = ({ next, status }) => status !== "closed" && Boolean(next?.date) && next.date <= today();

/** What to do next for this application, and when. */
function nextStep({ id, next, status }) {
  const key = `next:${id}`;
  const close = () => { editing.delete(key); drafts.delete(`${key}:text`); drafts.delete(`${key}:date`); };
  if (!editing.has(key)) {
    if (!next && status === "closed") return null;
    const label = next ? [next.date && shortDate(next.date), next.text].filter(Boolean).join(": ") : "Add a next step";
    return el("button", { type: "button", className: `next${isDue({ next, status }) ? " due" : ""}`, textContent: label, title: next ? "Change this" : "",
      onclick: () => { editing.add(key); show(); focusOn(`${key}:text`); } });
  }
  const text = field("input", `${key}:text`, next?.text ?? "", { placeholder: "Such as: call the recruiter", ariaLabel: "Next step" });
  const day = field("input", `${key}:date`, next?.date ?? "", { type: "date", ariaLabel: "When" });
  const save = (words, date) => run(async () => { app.cv = await call("/api/vacancy/next", { vacancy: id, text: words, date }); close(); });
  text.onkeydown = event => { if (event.key === "Enter") save(text.value, day.value); if (event.key === "Escape") { close(); show(); } };
  return el("div", { className: "fields" }, text, day, row(button("Save", () => save(text.value, day.value), "main"),
    next ? button("Done", () => save("", ""), "") : null, button("Cancel", () => { close(); show(); }, "quiet")));
}

function vacancyCard(vacancy) {
  const { id, title, status, added, sent, matches, letter } = vacancy;
  const choice = el("select", { ariaLabel: `Status of ${title}`, data: { key: `status:${id}` } },
    Object.entries(app.cv.statuses).map(([value, textContent]) => el("option", { value, textContent })));
  choice.value = status;
  choice.onchange = () => move(id, choice.value);
  const waiting = app.cv.versions.waiting.find(other => other.id === id)?.count;
  const [job, employer] = jobAndEmployer(title);
  const facts = [employer, sent ? `Sent ${shortDate(sent)}` : added && `Added ${shortDate(added)}`, letter && "with a letter"];
  const card = el("article", { className: "vacancy", draggable: !editing.has(`next:${id}`) },
    el("button", { type: "button", className: "title", onclick: () => open(id) }, el("strong", { textContent: job }),
      el("small", { textContent: facts.filter(Boolean).join(" · ") })),
    matchBar(matches) ?? el("small", { textContent: "Not compared yet" }),
    waiting ? el("small", { className: "note", textContent: `${waiting} ${waiting === 1 ? "line" : "lines"} changed in your general CV` }) : null,
    nextStep(vacancy), el("div", { className: "foot" }, choice, iconButton("remove", `Remove ${title}`, () => remove(id, title), "danger")));
  card.ondragstart = event => event.dataTransfer.setData("text/plain", id);
  return card;
}

/** One status, with its vacancies. You can drag a vacancy to another column. */
function column(status, name) {
  const some = app.cv.vacancies.filter(vacancy => vacancy.status === status);
  const node = el("section", { className: "column", ariaLabel: name },
    el("h2", {}, name, some.length ? el("span", { className: "number", textContent: some.length }) : null), some.map(vacancyCard));
  node.ondragover = event => { event.preventDefault(); node.classList.add("over"); };
  node.ondragleave = event => { if (!node.contains(event.relatedTarget)) node.classList.remove("over"); };
  node.ondrop = event => {
    event.preventDefault();
    node.classList.remove("over");
    const id = event.dataTransfer.getData("text/plain");
    if (app.cv.vacancies.some(vacancy => vacancy.id === id && vacancy.status !== status)) move(id, status);
  };
  return node;
}

onShow(() => {
  const { closed, ...going } = app.cv.statuses;
  const done = app.cv.vacancies.filter(({ status }) => status === "closed");
  redraw($("vacancy-list"), app.cv.vacancies.length ? [
    el("div", { className: "board" }, Object.entries(going).map(([status, name]) => column(status, name))),
    done.length ? group("closed", closed, done.length, el("div", { className: "board" }, done.map(vacancyCard))) : null,
    hint("Drag a vacancy to another column, or choose its status on the card. Removed vacancies go to the folder personal/vacancies/deleted.")]
    : el("p", { textContent: "Paste a vacancy to get a CV of its own for that job. The AI compares the two, and can write a letter with it." }));
  if (!app.cv.vacancies.length) $("vacancy").hidden = false;
  const due = app.cv.vacancies.filter(isDue).length;
  $("due").hidden = !due;
  $("due").textContent = due;
  $("due").title = `${due} to do today`;
  $("no-vacancy").hidden = !app.cv.vacancies.length;
  const { exists, original, language } = app.cv.versions.translation;
  $("start-from").hidden = !exists;
  const version = $("version").value;
  if (exists) $("version").replaceChildren(el("option", { value: "", textContent: original }), el("option", { value: "translation:", textContent: language }));
  if (exists) $("version").value = version;
});

$("which").onchange = () => open($("which").value);
$("new-vacancy").onclick = () => { $("vacancy").hidden = false; $("job").focus(); };
const fields = [$("job"), $("job-text")];
fields.forEach(keepText);
$("vacancy").hidden = !fields.some(field => field.value);
const closeForm = () => { fields.forEach(clearText); $("vacancy").hidden = true; };
$("no-vacancy").onclick = closeForm;
$("vacancy").onsubmit = async event => {
  event.preventDefault();
  app.selected = null;
  await run(async () => { app.cv = await call("/api/vacancy", { title: $("job").value, text: $("job-text").value, version: $("version").value }); });
  if (app.message) return;
  closeForm();
  for (const name of ["letter", "ask-letter"]) drafts.delete(`${name}:${app.cv.vacancy}`);  // of an older vacancy with this name
  view("cv");
};
