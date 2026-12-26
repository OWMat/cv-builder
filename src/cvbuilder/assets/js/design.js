// The look of the CV: template, colour, letters and photo.

import { $, app, button, call, change, el, hint, onShow, redraw, row, run } from "./core.js";

const COLORS = { Black: "#000000", Navy: "#1f3a5f", Blue: "#1d5fa8", Green: "#0b6157", Olive: "#5a6414", Wine: "#7a2436", Rust: "#a34416", Plum: "#5b3a6e" };
const redesign = choices => change("/api/design", choices);

function gallery({ template }) {
  return el("div", { className: "gallery" }, Object.entries(app.cv.templates).map(([id, name]) =>
    el("button", { type: "button", ariaPressed: String(id === template), onclick: () => redesign({ template: id }), data: { key: `template:${id}` } },
      el("img", { src: `/template/${id}.png?${app.cv.vacancy}${app.cv.version}`, alt: "", loading: "lazy" }), name)));
}

function colors({ color }) {
  const own = el("input", { type: "color", value: color, title: "Another colour", ariaLabel: "Another colour" });
  own.onchange = () => redesign({ color: own.value });
  return el("div", { className: "row colors" }, Object.entries(COLORS).map(([name, value]) => {
    const swatch = button("", () => redesign({ color: value }), "swatch", { title: name, ariaLabel: name, ariaPressed: String(value === color) });
    swatch.style.background = value;
    return swatch;
  }), own);
}

function letters({ font }) {
  const names = { serif: "Serif", sans: "Sans", academic: "Academic" };
  return row(Object.entries(app.cv.fonts).map(([id, name]) =>
    button(names[id], () => redesign({ font: id }), "choice", { ariaPressed: String(id === font), style: `font-family: "${name}"` })));
}

function photo({ photo: isShown, hasPhoto }) {
  const file = el("input", { type: "file", accept: "image/*", hidden: true });
  file.onchange = () => { if (file.files[0]) crop(file.files[0]); };
  const shown = el("input", { type: "checkbox", checked: isShown, onchange: () => redesign({ photo: shown.checked }) });
  return [el("div", { className: "row" }, hasPhoto ? el("img", { className: "photo", src: `/photo.jpg?${app.cv.version}`, alt: "Your photo" }) : null,
    button(hasPhoto ? "Another photo" : "Choose a photo", () => file.click()), file,
    hasPhoto ? button("Remove", () => change("/api/photo/delete", {}), "quiet") : null),
    hasPhoto ? el("label", { className: "check" }, shown, "Show it on this CV") : null,
    hint("Common in Germany, optional in the Netherlands, better left out in the UK and the US. The AI never sees it.")];
}

/** Let the user cut a square out of a photo. Drawing it again also drops the hidden location data. */
async function crop(file) {
  const dialog = $("crop"), canvas = dialog.querySelector("canvas"), zoom = dialog.querySelector("input");
  const image = await createImageBitmap(file).catch(() => null);
  if (!image) return run(async () => { throw new Error("This photo cannot be opened. Try a JPG or PNG."); });
  const size = canvas.width, base = size / Math.min(image.width, image.height);
  let x = 0.5, y = 0.4;  // the middle of the cut, as part of the photo; faces are above the middle
  const draw = () => {
    const scale = base * zoom.value, width = image.width * scale, height = image.height * scale;
    const keep = (at, length) => Math.min(1 - size / 2 / length, Math.max(size / 2 / length, at));
    [x, y] = [keep(x, width), keep(y, height)];
    const context = canvas.getContext("2d");
    context.fillStyle = "#fff";
    context.fillRect(0, 0, size, size);
    context.drawImage(image, size / 2 - x * width, size / 2 - y * height, width, height);
  };
  zoom.value = 1;
  zoom.oninput = draw;
  canvas.onpointerdown = event => canvas.setPointerCapture(event.pointerId);
  canvas.onpointermove = event => {
    if (!event.buttons) return;
    const scale = base * zoom.value * canvas.clientWidth / size;
    x -= event.movementX / (image.width * scale);
    y -= event.movementY / (image.height * scale);
    draw();
  };
  for (const choice of dialog.querySelectorAll("button")) choice.onclick = () => dialog.close(choice.value);
  dialog.onclose = () => {
    if (dialog.returnValue !== "save") return;
    canvas.toBlob(blob => run(async () => { app.cv = await call("/api/photo", blob, {}); }), "image/jpeg", 0.9);
  };
  dialog.returnValue = "";
  draw();
  dialog.showModal();
}

onShow(() => {
  if (document.body.dataset.tab !== "design") return;  // the small pictures take some time to make
  const { design } = app.cv;
  redraw($("design"), el("h2", { textContent: "Template" }), gallery(design), el("h3", { textContent: "Colour" }), colors(design),
    el("h3", { textContent: "Letters" }), letters(design), el("h3", { textContent: "Photo" }), photo(design),
    app.cv.vacancy ? hint("This look is only for this vacancy.") : null);
});
