// Starts the page, and keeps it up to date.

import { $, app, busy, call, change, download, drafts, run, show, view } from "./core.js";
import { select } from "./page.js";
import "./improve.js";
import "./design.js";
import "./letter.js";
import "./interview.js";
import "./vacancies.js";
import "./career.js";
import "./settings.js";

for (const name of ["cv", "vacancies", "career", "settings"]) $(`to-${name}`).onclick = () => view(name);
for (const name of ["improve", "design", "letter", "interview"]) $(`tab-${name}`).onclick = () => {
  document.body.dataset.tab = name;
  select(null);
};

$("word").onclick = () => run(() => download("/cv.docx"));
/** The menu closes after a choice, and when you click somewhere else. */
document.addEventListener("click", event => {
  const menu = $("download");
  if (menu.open && !event.target.closest("#download > summary")) menu.open = false;
});
$("undo").onclick = () => change("/api/undo", {});
$("copy").onclick = () => run(async () => {
  const text = await (await fetch("/cv.txt")).text();
  await navigator.clipboard.writeText(text);
  return { text: "The text of your CV is copied" };
});

document.addEventListener("keydown", event => {
  const isTyping = event.target.matches("input, textarea, select");
  if (event.key === "Escape" && $("download").open) { $("download").open = false; return; }
  if (event.key === "Escape" && !isTyping && document.body.dataset.view === "cv" && app.selected) select(null);
  // In a line without new text the browser has nothing to undo, so there it means the last change to the CV.
  const isSavedLine = event.target.closest(".editor") && !drafts.has(event.target.dataset.key);
  if (event.key === "z" && (event.ctrlKey || event.metaKey) && !event.shiftKey && (!isTyping || isSavedLine) && app.cv?.canUndo) {
    event.preventDefault();
    $("undo").click();
  }
});

let build = "";  // the version that this page belongs to
/** After an update, this page starts again by itself. Text that was not saved yet stays. */
async function isOutdated() {
  const { build: now } = await call("/api/build");
  build ||= now;
  return now !== build;
}

/** Notes from the phone and edits in other programs show up by themselves. */
async function refresh() {
  if (busy.size) return;
  try {
    if (await isOutdated()) return location.reload();
    const found = [await call("/api/state"), await call("/api/knowledge"), await call("/api/settings")];
    if (busy.size || (app.cv && JSON.stringify(found) === JSON.stringify([app.cv, app.know, app.setup]))) return;
    [app.cv, app.know, app.setup] = found;
  } catch (error) {
    app.message = error.message;
  }
  show();
}

view("cv");
refresh();
setInterval(() => document.hidden || refresh(), 5000);
