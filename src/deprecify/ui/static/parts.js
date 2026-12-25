// Pieces that several pages share.

import { dot, h, link, plural, toast } from "./dom.js";
import { KIND, NeedToken, PART, SEVERITIES, SEVERITY, call, impact, isNew, live, placeLink, store } from "./store.js";

export const toProblem = (id) => `#/problems/${encodeURIComponent(id)}`;

export function problemRow(p, selected) {
  const about = [KIND[p.kind], p.subject, impact(p), PART[p.part]].filter(Boolean).join(", ");
  return h("a.row", {
    href: toProblem(p.id), "data-key": `row:${p.id}`,
    "aria-current": selected ? "true" : null, "aria-label": `${SEVERITY[p.severity]}: ${p.title}. ${about}. ${p.when}`,
  }, dot(p.severity), h("span", h("span.title", p.title), h("span.muted", about)), isNew(p) ? h("b.new", "New today") : h("span.muted", p.when));
}

export const facts = (rows, wide) => h(wide ? "dl.wide" : "dl", rows.filter(([, value]) => value)
  .map(([name, value]) => [h("dt", name), h("dd", value)]));

export const card = (title, side, ...body) =>
  h("section.card", h("div.head", h("h2", title), h("span.space"), side), ...body);

export const empty = (title, ...text) => h("div.empty", h("h2", title), h("p.muted", ...text));

// How many of each seriousness, as one bar. Click a part to see them.
export function severityBar(list) {
  const count = (name) => list.filter((p) => p.severity === name).length;
  return h("div.bar", SEVERITIES.filter(count).map((name) => h("a", {
    href: "#/problems", title: `${count(name)} ${SEVERITY[name].toLowerCase()}`,
    "aria-label": `${count(name)} ${SEVERITY[name].toLowerCase()}`,
    style: { "flex-grow": count(name), background: `var(--${name})` },
    onclick: () => Object.assign(store, { severity: name, kind: "", query: "" }),
  })));
}

// ---- Code around a place ------------------------------------------------------------

const kept = new Map(); // code already asked for: "scan file line" -> snippet

async function snippet(place) {
  const key = `${store.report.scanned} ${place.file} ${place.line}`;
  if (store.report.code) return store.report.code[`${place.file}:${place.line}`];
  if (!kept.has(key)) {
    const query = new URLSearchParams({ file: place.file, line: String(place.line) });
    const { ok, body } = await call(`code?${query}`);
    kept.set(key, ok ? body : null);
  }
  return kept.get(key);
}

const lines = (found) => h("pre.code", { tabindex: "0", "aria-label": `Code in ${found.file}` },
  found.lines.map((text, i) => h("span", { class: found.start + i === found.line ? "hit" : null },
    h("i", found.start + i), text || " ")));

// One place: its file and line, and the code when it's opened (only on a live dashboard).
function placeRow(place, open) {
  const name = h("span.mono", `${place.file}:${place.line}`), url = placeLink(place);
  const what = place.what && !place.file.endsWith(place.what) ? h("code.muted", place.what) : null;
  if (!live && !store.report.code?.[`${place.file}:${place.line}`]) return h("div.place", url ? link(url, name) : name, what);
  const box = h("details.place", { open }, h("summary", name, what));
  const show = async () => {
    if (!box.open || box.dataset.asked) return;
    box.dataset.asked = "yes";
    try {
      const found = await snippet(place);
      box.append(found ? lines(found) : h("p.muted", "This code has changed. Scan again to refresh."));
    } catch (error) {
      if (!(error instanceof NeedToken)) toast("The dashboard has stopped. Is `deprecify ui` still running?");
    }
  };
  box.addEventListener("toggle", show);
  show();
  return box;
}

const FIRST = 8;
export function placeList(places, open = 1) {
  const list = h("div.places", places.slice(0, FIRST).map((place, i) => placeRow(place, i < open)));
  const rest = places.slice(FIRST);
  if (rest.length) {
    const more = h("button.button.quiet", { type: "button" }, `Show ${plural(rest.length, "more place")}`);
    more.addEventListener("click", () => more.replaceWith(...rest.map((place) => placeRow(place, false))));
    list.append(more);
  }
  return list;
}
