// The CV as it will be sent. Every line on it can be clicked.

import { $, app, busy, drafts, el, jobAndEmployer, onShow, openGroup, plain, redraw, show, focusOn } from "./core.js";

/** The open line: found by its text, or by its place when the text has changed. */
export function openLine() {
  if (!app.selected) return undefined;
  const { text, start } = app.selected;
  const { lines } = app.cv;
  const line = lines.find(line => line.text === text && line.start === start)
    ?? lines.find(line => line.text === text) ?? lines.find(line => line.start === start);
  app.selected = line ? { text: line.text, start: line.start } : null;
  return line;
}

export function select(line) {
  app.selected = line && { text: line.text, start: line.start };
  if (line) document.body.dataset.tab = "improve";
  show();
  $("side").scrollTop = 0;
  if (!line) return;
  focusOn(`edit:${line.text}`);
  // In a narrow window the panel is below the page, and then the text field matters more.
  if (matchMedia("(min-width: 1001px)").matches) document.querySelector(".spot.open")?.scrollIntoView({ block: "nearest", behavior: "smooth" });
}

export const isUnsaved = line => ["edit", "right"].some(part => drafts.has(`${part}:${line.text}`));

/** What waits for you at a line. */
function mark(line) {
  if (line.unsure.length) return ["check", "Is this true?"];
  if (isUnsaved(line)) return ["check", "Not saved"];
  if (busy.has(`ask:${line.text}`)) return ["busy", "Writing options"];
  const latest = line.options.findLast(option => option.round)?.round;
  if (latest && !line.options.some(option => option.text === line.text)) return ["ready", "Options to choose from"];
  const ideas = app.cv.jobs.find(job => job.start === line.start)?.proposals.length;
  if (ideas) return ["ready", ideas === 1 ? "A better line" : `${ideas} better lines`];
  if (app.cv.whole.plan.proposals.some(({ line: text }) => text === line.text)) return ["ready", "A proposal"];
  return line.tip ? ["ready", "A tip"] : null;
}

function spots(page) {
  const open = openLine();
  return app.cv.lines.flatMap(line => line.places.filter(place => place.page === page).map(place => {
    const note = mark(line);
    const spot = el("button", { type: "button", className: `spot${line === open ? " open" : ""}`, data: { key: `spot:${line.start}` },
      ariaLabel: [plain(line.text), note?.[1]].filter(Boolean).join(". "), onclick: () => select(line) });
    const sizes = { left: place.x, top: place.y, width: place.width, height: place.height };
    for (const [side, size] of Object.entries(sizes)) spot.style[side] = `${size * 100}%`;
    return note ? [spot, flag(line, place, note)] : spot;
  }).flat());
}

/** A coloured line beside the page, next to a line of the CV that has something for you. */
function flag(line, place, [kind, text]) {
  const side = place.x > 0.5 ? "right" : "left";
  const node = el("button", { type: "button", tabIndex: -1, ariaHidden: "true", className: `flag ${side} ${kind}`, onclick: () => select(line) },
    el("span", { textContent: text }));
  node.style.top = `${place.y * 100}%`;
  node.style.height = `${place.height * 100}%`;
  return node;
}

onShow(() => {
  const { cv } = app;
  const isLetter = document.body.dataset.tab === "letter" && cv.letter.pages > 0;
  const [path, count, name] = isLetter ? ["letter", cv.letter.pages, "letter"] : ["page", cv.pages, "CV"];
  const shown = `${path} ${count} ${cv.version}`;
  if ($("pages").dataset.shown !== shown) {
    $("pages").dataset.shown = shown;
    const sheets = Array.from({ length: count }, (_, page) => el("div", { className: "sheet" },
      el("img", { src: `/${path}/${page}.png?${cv.version}`, alt: `Page ${page + 1} of your ${name}` }), el("div")));
    // The old page stays until the new one is there, so a change does not make the screen flash.
    const token = shown;
    Promise.all(sheets.map(sheet => sheet.firstChild.decode().catch(() => {}))).then(() => {
      if ($("pages").dataset.shown !== token) return;
      $("pages").replaceChildren(...sheets);
      drawSpots();
    });
  }
  drawSpots();
  drawList();
  $("undo").disabled = !cv.canUndo;
  $("pdf").href = isLetter ? "/letter.pdf" : "/cv.pdf";
  $("pdf").firstChild.data = isLetter ? "Letter as PDF" : "PDF";
  $("word").hidden = $("copy").hidden = isLetter;
  const sent = cv.vacancies.find(({ id }) => id === cv.vacancy);
  $("sent-cv").hidden = !sent?.sent;
  $("sent-letter").hidden = !sent?.sent || !sent.sentLetter;
  if (sent?.sent) {
    $("sent-cv").href = `/sent/${sent.id}/cv.pdf`;
    $("sent-letter").href = `/sent/${sent.id}/letter.pdf`;
    $("sent-cv").firstChild.data = `What you sent on ${new Date(`${sent.sent}T00:00`).toLocaleDateString(undefined, { day: "numeric", month: "long" })}`;
  }
  const guesses = isLetter ? cv.letter.guesses.length : unchecked().length;
  $("unchecked").hidden = !guesses;
  $("unchecked").firstChild.data = `Check ${guesses} ${isLetter ? "guess" : "line"}${guesses === 1 ? "" : isLetter ? "es" : "s"} first`;
});

/** All CVs: a list beside the page, or a menu above it in a narrow window. */
function drawList() {
  const { open, statuses, vacancies, versions: { translation } } = app.cv;
  const general = translation.exists
    ? [["", "General CV", translation.original], ["translation:", "General CV", translation.language]] : [["", "General CV", ""]];
  $("which").replaceChildren(...general.map(([value, name, language]) => el("option", { value, textContent: language ? `${name} (${language})` : name })),
    ...vacancies.map(({ id, title }) => el("option", { value: id, textContent: title })));
  $("which").value = open;
  const choose = id => { $("which").value = id; $("which").onchange(); };
  const item = (id, name, about, kind, status) => el("button", { type: "button", data: { key: `cv:${id}` }, ariaCurrent: id === open ? "page" : null,
    title: status, onclick: () => choose(id) }, el("i", { className: `dot ${kind}` }), el("strong", { textContent: name }),
    about ? el("small", { textContent: about }) : null);
  // A closed one is only in the list while it is open; the others are on the screen with vacancies.
  const going = vacancies.filter(({ id, status }) => status !== "closed" || id === open);
  redraw($("cvs"), el("h2", { textContent: "Your CVs" }), general.map(([id, name, language]) => item(id, name, language, "general", "")),
    going.map(({ id, title, status }) => {
      const [job, employer] = jobAndEmployer(title);
      return item(id, job, [employer, statuses[status]].filter(Boolean).join(" · "), status, title);
    }));
}

/** Lines with something that the AI added and nobody confirmed. */
export const unchecked = () => app.cv.lines.filter(line => line.unsure.length);

$("unchecked").onclick = () => {
  if (document.body.dataset.tab === "letter" && app.cv.letter.pages) return;  // they are in the panel already
  document.body.dataset.tab = "improve";
  openGroup("unsure");
  select(null);
};

function drawSpots() {
  const isLetter = $("pages").dataset.shown.startsWith("letter");
  [...$("pages").children].forEach((sheet, page) => {
    const layer = sheet.lastChild, focused = layer.contains(document.activeElement) ? document.activeElement.dataset.key : null;
    layer.replaceChildren(...(isLetter ? [] : spots(page)));
    if (focused) [...layer.children].find(spot => spot.dataset.key === focused)?.focus({ preventScroll: true });
  });
}
