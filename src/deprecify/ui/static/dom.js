// Small helpers that build the page. Every value from a scan reaches the page as text, never as
// HTML, so a file name or a line of code can't become part of the page.

function fill(el, attrs, children) {
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined || value === false) continue;
    if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (key === "style") for (const [name, v] of Object.entries(value)) el.style.setProperty(name, v);
    else el.setAttribute(key, value === true ? "" : value);
  }
  el.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false && c !== "")
    .map((c) => (c instanceof Node ? c : String(c))));
  return el;
}

function make(create, name, attrs, children) {
  const [tag, ...classes] = name.split(".");
  const el = create(tag);
  if (classes.length) el.setAttribute("class", classes.join(" "));
  const plain = attrs && !(attrs instanceof Node) && !Array.isArray(attrs) && typeof attrs === "object";
  return fill(el, plain ? attrs : {}, plain ? children : [attrs, ...children]);
}

// h("button.button.main", { onclick }, "Fix it"): the attributes may be left out.
export const h = (name, attrs, ...children) => make((tag) => document.createElement(tag), name, attrs, children);
export const svg = (name, attrs, ...children) =>
  make((tag) => document.createElementNS("http://www.w3.org/2000/svg", tag), name, attrs, children);

const PATHS = {
  overview: "M3 10a7 7 0 1 1 14 0M10 10l3-3M5 15h10",
  problems: "M10 3 18 16.5H2zM10 8v4M10 14.4v.1",
  map: "M3 3h8v14H3zM11 3h6v6h-6zM11 9h6v8h-6z",
  code: "M7 5.5 2.5 10 7 14.5M13 5.5l4.5 4.5-4.5 4.5",
  share: "M10 12.5V3M6.5 6.5 10 3l3.5 3.5M4 11v6h12v-6",
  packages: "M10 2.5 17 6v8l-7 3.5L3 14V6zM3 6l7 3.5L17 6M10 9.5v8",
  licences: "M5 2.5h7l3.5 3.5v11.5H5zM12 2.5V6h3.5M7.5 10h5M7.5 13h5",
  plan: "M4 5l1.5 1.5L8 4M4 11l1.5 1.5L8 10M11 5.5h6M11 11.5h6M11 16.5h6M4.5 16.5h2",
  history: "M3 15l4-5 3 3 6-8M3 17.5h14",
  settings: "M3 6h8M15 6h2M3 14h2M9 14h8M13 4a2 2 0 1 0 0 4 2 2 0 1 0 0-4M7 12a2 2 0 1 0 0 4 2 2 0 1 0 0-4",
  search: "M9 3.5a5.5 5.5 0 1 0 0 11 5.5 5.5 0 1 0 0-11M13 13l4 4",
};
export const icon = (name) =>
  svg("svg.icon", { viewBox: "0 0 20 20", "aria-hidden": "true" }, svg("path", { d: PATHS[name] }));

// A small mark: a severity, "ok" or "brand". app.css gives each its colour and shape.
export const dot = (kind) => h(`i.dot.${kind}`, { "aria-hidden": "true" });
export const plural = (n, word) => `${n.toLocaleString("en-GB")} ${word}${n === 1 ? "" : "s"}`;
export const space = () => h("span.space");

// Links only go to https pages, and never say where they came from.
export function link(url, text) {
  if (typeof url !== "string" || !url.startsWith("https://")) return h("span", text);
  return h("a", { href: url, rel: "noopener noreferrer", target: "_blank" }, text);
}

export function day(iso, withYear = true) {
  const options = { day: "numeric", month: withYear ? "long" : "short", timeZone: "UTC" };
  if (withYear) options.year = "numeric";
  return new Date(`${iso.slice(0, 10)}T00:00:00Z`).toLocaleDateString("en-GB", options);
}

export function ago(iso) {
  const minutes = Math.round((Date.now() - new Date(iso)) / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${plural(minutes, "minute")} ago`;
  if (minutes < 1440) return `${plural(Math.round(minutes / 60), "hour")} ago`;
  return `on ${day(iso)}`;
}

let hiding;
export function toast(message) {
  let box = document.getElementById("toast");
  if (!box) document.body.append(box = h("div", { id: "toast", role: "status" }));
  box.textContent = message;
  box.classList.add("on");
  clearTimeout(hiding);
  hiding = setTimeout(() => box.classList.remove("on"), 3200);
}

export const copyButton = (text, label = "Copy") => h("button.button", { type: "button", onclick: async () => {
  try {
    await navigator.clipboard.writeText(text);
    toast("Copied");
  } catch {
    toast("Select the text to copy it");
  }
} }, label);

// A row of choices, one of them on: segments([["", "All"], ...], current, choose, "Seriousness")
export const segments = (choices, current, choose, label) => h("div.segments", { role: "group", "aria-label": label },
  choices.map(([value, text, colour]) => h("button", {
    type: "button", "aria-pressed": String(value === current), "data-key": `${label}:${value}`,
    onclick: () => choose(value),
  }, colour ? dot(colour) : null, text)));
