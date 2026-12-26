// The list of vacancies: how far each application is.

import { $, app, call, change, clearText, drafts, el, group, hint, iconButton, jobAndEmployer, keepText, matchBar, onShow, redraw, run, view } from "./core.js";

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

function vacancyCard({ id, title, status, added, matches, letter }) {
  const choice = el("select", { ariaLabel: `Status of ${title}`, data: { key: `status:${id}` } },
    Object.entries(app.cv.statuses).map(([value, textContent]) => el("option", { value, textContent })));
  choice.value = status;
  choice.onchange = () => move(id, choice.value);
  const waiting = app.cv.versions.waiting.find(other => other.id === id)?.count;
  const [job, employer] = jobAndEmployer(title);
  const facts = [employer, added && `Added ${new Date(added).toLocaleDateString(undefined, { day: "numeric", month: "short" })}`, letter && "with a letter"];
  const card = el("article", { className: "vacancy", draggable: true },
    el("button", { type: "button", className: "title", onclick: () => open(id) }, el("strong", { textContent: job }),
      el("small", { textContent: facts.filter(Boolean).join(" · ") })),
    matchBar(matches) ?? el("small", { textContent: "Not compared yet" }),
    waiting ? el("small", { className: "note", textContent: `${waiting} ${waiting === 1 ? "line" : "lines"} changed in your general CV` }) : null,
    el("div", { className: "foot" }, choice, iconButton("remove", `Remove ${title}`, () => remove(id, title), "danger")));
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
