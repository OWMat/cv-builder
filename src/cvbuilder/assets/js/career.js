// What the app knows about a career: cards on the right, and new notes on the left.

import { $, app, busy, button, call, change, clearText, compare, drafts, editing, el, field, focusOn, hint, keepText, learn, onShow, recall, redraw,
  remember, run, show } from "./core.js";
import { talkButton } from "./talk.js";

let questions = recall("questions");  // they stay when the window closes, because answers can be half done
function setQuestions(list) {
  questions = list;
  remember("questions", list);
}

function cardFields(key, card) {
  const title = field("input", `${key}:title`, card.title, { placeholder: "Title", ariaLabel: "Title" });
  const when = field("input", `${key}:when`, card.when, { placeholder: "When, such as: since March 2025", ariaLabel: "When" });
  const kind = field("select", `${key}:kind`, "", { ariaLabel: "Kind" });
  kind.append(...Object.entries(app.know.kinds).map(([value, textContent]) => el("option", { value, textContent })));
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
    app.know = await call("/api/card", { ...read(), private: secret.checked, card: card.id });
    closeForm(key);
    return { text: "Card saved" };
  });
  const remove = () => run(async () => {
    app.know = await call("/api/card/delete", { card: card.id });
    const { deleted } = app.know;
    closeForm(key);
    return { text: "Card deleted", undo: () => learn("/api/card/restore", { deleted, card: card.id }) };
  });
  return el("div", { className: "card open" }, fields,
    el("div", { className: "row" }, el("label", { className: "check" }, secret, "Private: never send this to an AI")),
    el("div", { className: "row" }, button("Save", save, "main"), button("Cancel", () => { closeForm(key); show(); }),
      card.id ? button("Delete", remove, "quiet") : null));
}

function showCards() {
  const wanted = $("search").value.trim().toLowerCase();
  const cards = app.know.cards.filter(card => `${card.title} ${card.when} ${card.body}`.toLowerCase().includes(wanted));
  const list = Object.entries(app.know.kinds).map(([kind, title]) => {
    const some = cards.filter(card => card.kind === kind);
    return some.length ? [el("h3", { textContent: title }), some.map(card => editing.has(`card:${card.id}`) ? cardForm(card)
      : el("details", { className: "item", data: { key: `card:${card.id}` }, open: Boolean(wanted) },
        el("summary", {}, el("div", {}, el("strong", { textContent: card.title }), " ",
          el("span", { className: "badge", textContent: [card.private && "private", card.when].filter(Boolean).join(" · ") }),
          card.private ? null : el("small", { textContent: card.body }))),
        el("div", { className: "body", textContent: card.body }),
        el("div", { className: "row" }, button("Edit", () => { editing.add(`card:${card.id}`); show(); }))))] : null;
  });
  const empty = app.know.cards.length ? "Nothing found." : "Still empty. Write something on the left, or add an old CV.";
  redraw($("cards"), editing.has("card:") ? cardForm({ id: "", title: "", when: "", kind: "work", body: "", private: false }) : null,
    list, cards.length ? null : el("p", { className: "hint", textContent: empty }));
}

function proposal(note, change, position) {
  const key = `change:${note.id}:${change.title}`;
  const finish = async data => { app.know = await call("/api/note/accept", { note: note.id, position, ...data }); closeForm(key); };
  const what = el("p", {}, el("strong", { textContent: change.card ? `Update “${change.title}”` : `New card “${change.title}”` }), ` ${change.summary}`);
  if (editing.has(key)) {
    const [fields, read] = cardFields(key, change);
    return el("div", { className: "change" }, what, fields, el("div", { className: "row" },
      button("Save this", () => run(() => finish(read())), "main"), button("Cancel", () => { closeForm(key); show(); })));
  }
  const { title, kind, when, body } = change;
  const tags = { new: "ins", cut: "del" };
  const text = compare(change.before, body).map(([part, words]) => change.before && tags[part] ? el(tags[part], { textContent: words }) : words);
  if (change.stale) return el("div", { className: "change" }, what, hint("This card has another text by now, so this proposal does not fit any more."),
    el("div", { className: "row" }, button("Sort again", () => sort(note.id), "", { disabled: busy.has(`sort:${note.id}`) || !app.cv.ai }),
      button("Skip", () => learn("/api/note/skip", { note: note.id, position }), "quiet")));
  return el("div", { className: "change" }, what, el("div", { className: "body" }, text), el("div", { className: "row" },
    button("Accept", () => run(() => finish({ title, kind, when, body })), "main"),
    button("Edit", () => { editing.add(key); show(); }), button("Skip", () => learn("/api/note/skip", { note: note.id, position }))));
}

export const sort = id => run(async () => { app.know = await call("/api/note/sort", { note: id }); }, `sort:${id}`, "Sorting your note…");

/** Save a note, and let the AI sort it when there is one. */
export async function addNote(send) {
  let added = "";
  await run(async () => { app.know = await send(); added = app.know.added; }, "add", "Saving…");
  if (added && app.cv.ai) sort(added);
  return Boolean(added);
}

export function answerBox(key, question, source) {
  const box = field("textarea", key, "", { rows: 2, placeholder: "Your answer", ariaLabel: question });
  const close = () => { drafts.delete(key); setQuestions(questions.filter(other => other.question !== question)); show(); };
  const save = async () => {
    const text = `Question: ${question}\nAnswer: ${box.value}`;
    if (box.value.trim() && await addNote(() => call("/api/note", { text, source }))) close();
  };
  const asked = questions.some(other => other.question === question);
  return el("div", {}, box, el("div", { className: "row" }, button("Save answer", save), talkButton(key), asked ? button("Not now", close, "quiet") : null));
}

export function noteCard(note) {
  const working = busy.has(`sort:${note.id}`);
  const short = note.text.length > 260 ? `${note.text.slice(0, 260)}…` : note.text;
  const nothing = note.sorted && !note.changes.length && !note.questions.length;
  return el("div", { className: "card note" },
    el("p", {}, el("strong", { textContent: { typed: "Your note", interview: "Your answer" }[note.source] ?? `From ${note.source}` })),
    el("div", { className: "body", textContent: note.sorted ? short : note.text }),
    note.changes.length > 1 ? el("div", { className: "row" }, button(`Accept all ${note.changes.length}`,
      () => learn("/api/note/accept-all", { note: note.id }), "main")) : null,
    note.changes.map((change, position) => proposal(note, change, position)),
    note.changes.length ? null : note.questions.map((question, position) => el("div", { className: "change" }, el("p", { textContent: question }),
      answerBox(`answer:${note.id}:${position}`, question, "interview"))),
    nothing ? el("p", { className: "hint", textContent: "The AI found nothing new in this note." }) : null,
    el("div", { className: "row" },
      note.changes.length ? null : button(working ? "Sorting…" : note.sorted ? "Sort again" : "Sort with AI", () => sort(note.id), "", { disabled: working || !app.cv.ai }),
      button(note.sorted ? "Done with this note" : "Put away", () => learn("/api/note/finish", { note: note.id }), "quiet")));
}

function phoneCard(link) {
  return el("div", { className: "card phone" }, el("img", { src: `/phone.svg?${encodeURIComponent(link)}`, alt: "QR code with the link for your phone" }),
    el("div", {}, el("p", {}, "Scan this with the camera of your phone. The phone has to be on the same Wi-Fi as this computer."),
      el("p", {}, el("small", { textContent: link })),
      hint("The connection is not encrypted, so use it at home and not on a public network. If the page does not open, Windows may be blocking it: allow Python on private networks."),
      button("Turn off", () => change("/api/phone", { on: false }))));
}

onShow(() => {
  redraw($("questions"), questions.map(({ question, why }) => el("div", { className: "card" }, el("p", {}, el("strong", { textContent: question })),
    hint(why), answerBox(`question:${question}`, question, "interview"))));
  redraw($("notes"), app.know.notes.map(noteCard));
  showCards();
  const count = app.know.notes.length;
  $("to-sort").hidden = !count;
  $("to-sort").textContent = count;
  $("to-sort").title = `${count} to sort`;
  const weeks = Math.floor(app.know.quietDays / 7);
  $("quiet").hidden = weeks < 4;
  $("quiet").textContent = `You last wrote something down ${weeks} weeks ago. What did you finish since then, and what changed because of it?`;
  $("ask-me").disabled = !app.cv.ai || busy.has("interview");
  redraw($("talk"), talkButton("thought"));
  $("to-phone").hidden = Boolean(app.cv.phone);
  redraw($("phone"), app.cv.phone ? phoneCard(app.cv.phone) : null);
});

$("ask-me").onclick = () => run(async () => { setQuestions((await call("/api/interview", {})).questions); }, "interview", "Thinking of good questions…");
$("to-phone").onclick = () => change("/api/phone", { on: true });
$("new-card").onclick = () => { editing.add("card:"); show(); focusOn("card::title"); };
$("search").oninput = () => showCards();
$("composer").onsubmit = async event => {
  event.preventDefault();
  const text = $("thought").value;
  if (text.trim() && await addNote(() => call("/api/note", { text }))) clearText($("thought"));
};
keepText($("thought"));
$("file").onchange = () => {
  const [file] = $("file").files;
  $("file").value = "";
  if (file) addNote(() => call(`/api/file?name=${encodeURIComponent(file.name)}`, file, {}));
};
