// The list of vacancies: how far each application is.

import { $, app, button, call, change, el, hint, onShow, redraw, run, view } from "./core.js";

const open = async vacancy => {
  app.selected = null;
  await change("/api/open", { vacancy });
  if (!app.message) view("cv");
};

function vacancyRow({ id, title, status, added, matches, letter }) {
  const choice = el("select", { ariaLabel: `Status of ${title}`, data: { key: `status:${id}` } },
    Object.entries(app.cv.statuses).map(([value, textContent]) => el("option", { value, textContent })));
  choice.value = status;
  choice.onchange = () => change("/api/vacancy/status", { vacancy: id, status: choice.value });
  const counted = Object.entries(matches).filter(([, count]) => count).map(([name, count]) => `${count} ${name}`);
  const facts = [added && new Date(added).toLocaleDateString(undefined, { day: "numeric", month: "long" }),
    counted.join(", ") || "not compared yet", letter && "with a letter"].filter(Boolean);
  return el("div", { className: `vacancy ${status}` },
    el("button", { type: "button", className: "title", onclick: () => open(id) }, el("strong", { textContent: title }), el("small", { textContent: facts.join(" · ") })),
    choice, button("Remove", () => change("/api/vacancy/delete", { vacancy: id }), "quiet danger"));
}

onShow(() => {
  redraw($("vacancy-list"), app.cv.vacancies.map(vacancyRow),
    app.cv.vacancies.length ? hint("Removed vacancies go to the folder personal/vacancies/deleted.")
      : el("p", { textContent: "Paste a vacancy to get a CV of its own for that job. The AI compares the two, and can write a letter with it." }));
  if (!app.cv.vacancies.length) $("vacancy").hidden = false;
  $("no-vacancy").hidden = !app.cv.vacancies.length;
});

$("which").onchange = () => open($("which").value);
$("new-vacancy").onclick = () => { $("vacancy").hidden = false; $("job").focus(); };
$("no-vacancy").onclick = () => { $("vacancy").hidden = true; };
$("vacancy").onsubmit = async event => {
  event.preventDefault();
  app.selected = null;
  await run(async () => { app.cv = await call("/api/vacancy", { title: $("job").value, text: $("job-text").value }); });
  if (app.message) return;
  $("vacancy").reset();
  $("vacancy").hidden = true;
  view("cv");
};
