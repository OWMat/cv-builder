// Talk instead of type. The browser turns speech into text, on this computer when it can.

import { app, button, drafts, el, show } from "./core.js";

const Recognition = window.SpeechRecognition ?? window.webkitSpeechRecognition;
const LANGUAGES = { "nl-NL": "Dutch", "en-US": "English" };
const isEdge = navigator.userAgentData?.brands.some(({ brand }) => brand === "Microsoft Edge");
const [browser, company] = isEdge ? ["Edge", "Microsoft"] : ["Chrome", "Google"];

let language = localStorage.getItem("talk") ?? (navigator.language.startsWith("nl") ? "nl-NL" : "en-US");
let asking = null;    // the field with the question whether it may start: { key, place }
let listening = null; // the field that you are talking to: { key, recognition }

const boxOf = key => [...document.querySelectorAll("textarea[data-key]")].find(node => node.dataset.key === key);

/** Where the browser can do the work: "available" here, "downloadable" first, or only "online". */
async function findPlace() {
  if (!Recognition.available) return "online";
  const place = await Recognition.available({ langs: [language], processLocally: true }).catch(() => "unavailable");
  return place === "unavailable" ? "online" : place;
}

function write(key, text) {
  const box = boxOf(key);
  const before = box?.value ?? drafts.get(key) ?? "";
  const value = `${before}${before && !/\s$/.test(before) ? " " : ""}${text.trim()}`;
  if (box) box.value = value;
  if (key !== "thought") drafts.set(key, value);
}

const PROBLEMS = {
  "not-allowed": "The microphone is blocked. Allow it with the icon in the address bar or in the settings of your browser.",
  "audio-capture": "No microphone was found.",
  network: "Your speech could not be sent, because there is no connection.",
  "language-not-supported": "Your browser cannot do this language on your computer.",
};

function start(key, processLocally) {
  asking = null;
  const recognition = new Recognition();
  Object.assign(recognition, { lang: language, continuous: true, interimResults: false });
  if ("processLocally" in recognition) recognition.processLocally = processLocally;
  recognition.onresult = event => {
    for (const result of [...event.results].slice(event.resultIndex)) if (result.isFinal) write(key, result[0].transcript);
  };
  recognition.onerror = ({ error }) => { if (!["no-speech", "aborted"].includes(error)) app.message = PROBLEMS[error] ?? "The microphone stopped."; };
  recognition.onend = () => { if (listening?.recognition === recognition) listening = null; show(); };
  listening?.recognition.stop();
  listening = { key, recognition };
  recognition.start();
  show();
}

async function ask(key) {
  const place = await findPlace();
  if (place === "available") return start(key, true);
  asking = { key, place };
  show();
}

async function install(key) {
  asking = { key, place: "downloading" };
  show();
  const isReady = await Recognition.install({ langs: [language], processLocally: true }).catch(() => false);
  if (asking?.key !== key) return;
  if (isReady) return start(key, true);
  asking = { key, place: "online" };
  show();
}

function question({ key, place }) {
  const cancel = button("Cancel", () => { asking = null; show(); }, "quiet");
  const name = LANGUAGES[language];
  if (place === "downloading") return [el("p", { textContent: `${browser} is downloading ${name} speech recognition…` }), cancel];
  if (place === "downloadable") return [el("p", { textContent: `${browser} can turn ${name} speech into text on this computer. It has to download a language file for that first.` }),
    button("Download and start", () => install(key), "main"), cancel];
  return [el("p", { textContent: `${browser} cannot do this for ${name} on your computer. If you go on, it sends your voice to ${company}, which turns it into text.` }),
    button("Start anyway", () => start(key, false), "main"), cancel];
}

/** A button to talk to a text field, or nothing in a browser that cannot do it. */
export function talkButton(key) {
  if (!Recognition) return null;
  if (listening?.key === key) return button("Stop listening", () => listening.recognition.stop(), "listening");
  const choice = el("select", { ariaLabel: "The language you speak" }, Object.entries(LANGUAGES).map(([value, textContent]) => el("option", { value, textContent })));
  choice.value = language;
  choice.onchange = () => { language = choice.value; localStorage.setItem("talk", language); asking = null; show(); };
  const isAsking = asking?.key === key;
  return el("span", { className: `talk${isAsking ? " asking" : ""}` }, button("Talk", () => ask(key)), choice,
    isAsking ? el("div", { className: "note-box" }, question(asking)) : null);
}
