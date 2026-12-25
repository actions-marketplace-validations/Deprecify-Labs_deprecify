// The whole project at a glance: a box for each file, as big as its code, in the colour of the
// worst problem in it. Click a folder to go in, or a file to see its problems.

import { dot, h, plural } from "../dom.js";
import { SEVERITIES, live, placeLink, problems, store } from "../store.js";
import { card, empty, problemRow } from "../parts.js";
import { treemap } from "../treemap.js";
import { draw, go } from "../app.js";

const toMap = (path) => `#/map/${path.split("/").map(encodeURIComponent).join("/")}`;
const seen = { rest: null, all: "" }; // rest: the small files that were opened together

// file -> its problems, the worst first
function byFile() {
  const found = new Map();
  for (const p of problems()) for (const file of new Set(p.places.map((place) => place.file))) found.set(file, [...(found.get(file) || []), p]);
  return found;
}
const worst = (list) => SEVERITIES.find((name) => list.some((p) => p.severity === name)) || "";
const says = (list) => (list.length ? plural(list.length, "problem") : "");
const told = (size, list) => `${plural(size, "line")}${list.length ? `, ${says(list)}` : ", no problem found"}`;

function join(key, path, label, kids, extra = {}) {
  const size = kids.reduce((sum, kid) => sum + kid.size, 0), list = [...new Set(kids.flatMap((kid) => kid.list))];
  return { key, path, label, size, list, kids, colour: worst(list), note: says(list), about: told(size, list), ...extra };
}

// The folders and files as nodes. A folder with only one folder in it is shown as one: "src/main".
function node(name, inside, above, found) {
  const path = above ? `${above}/${name}` : name;
  if (typeof inside === "number") {
    const list = found.get(path) || [];
    return { key: path, path, label: name, size: inside, list, kids: null, colour: worst(list), note: says(list), about: told(inside, list) };
  }
  const kids = Object.entries(inside).map(([kid, what]) => node(kid, what, path, found));
  if (kids.length === 1 && kids[0].kids && name) return { ...kids[0], label: `${name}/${kids[0].label}` };
  return join(path, path, name ? `${name}/` : "", kids);
}

const files = (one) => (one.kids ? one.kids.flatMap(files) : [one]);
// The way from the top to a path: [everything, a folder in it, ..., the file or folder].
function way(top, path) {
  const steps = [top];
  for (let next = top; next && next.path !== path;) {
    next = next.kids?.find((kid) => kid.path === path || (kid.kids && path.startsWith(`${kid.path}/`)));
    if (next) steps.push(next);
  }
  return steps.at(-1).path === path ? steps : [top];
}

function crumbs(folder) {
  if (!folder.path && !seen.rest) return null;
  const parts = folder.path ? folder.path.split("/") : [], step = (path, label, last) =>
    h("a", { href: toMap(path), "aria-current": last ? "true" : null, onclick: () => { if (seen.rest) seen.rest = null, draw(); } }, label);
  return h("nav.path", { "aria-label": "Where you are" }, step("", store.report.repo.name, !parts.length && !seen.rest),
    parts.map((part, i) => step(parts.slice(0, i + 1).join("/"), part, i === parts.length - 1 && !seen.rest)),
    seen.rest ? h("a", { href: toMap(folder.path), "aria-current": "true" }, seen.rest.label) : null);
}

function fileCard(file) {
  const url = live ? "" : placeLink({ file: file.path, line: 1 });
  return card(file.path, h("span.muted", file.about), file.list.length ? file.list.map((p) => problemRow(p))
    : h("p.muted.inside", "Deprecify found nothing in this file."), url ? h("div.inside", h("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, "Read it on GitHub")) : null);
}

const FIRST = 12;
function folderCard(folder) {
  const order = (file) => SEVERITIES.indexOf(file.colour), list = files(folder).filter((file) => file.list.length)
    .sort((a, b) => order(a) - order(b) || b.list.length - a.list.length || a.path.localeCompare(b.path));
  if (!list.length) return h("p.muted", "Deprecify found nothing in these files.");
  const rows = seen.all === folder.key ? list : list.slice(0, FIRST);
  return card("Files with problems", h("span.muted", list.length.toLocaleString("en-GB")), rows.map((file) =>
    h("a.row", { href: toMap(file.path), "data-key": `file:${file.path}` }, dot(file.colour), h("span", h("span.title", file.path), h("span.muted", plural(file.size, "line"))), h("span.muted", file.note))),
  rows.length < list.length ? h("div.inside", h("button.button.quiet", { type: "button", onclick: () => { seen.all = folder.key; draw(); } }, `Show ${plural(list.length - FIRST, "more file")}`)) : null);
}

export function mapPage() {
  const root = node("", store.report.map, "", byFile());
  if (!root.kids.length) return h("div.page", empty("No code to draw", "Deprecify read no file here."));
  const steps = way(root, store.part), file = steps.at(-1).kids ? null : steps.at(-1), folder = file ? steps.at(-2) : steps.at(-1);
  if (seen.rest && (seen.rest.from !== folder.key || file && !seen.rest.kids.includes(file))) seen.rest = null;
  const shown = seen.rest || folder;
  const choose = (one) => {
    if (one.rest) return seen.rest = one, draw();
    go(toMap(one.path));
  };
  const more = (above, rest) => join(`${above.key}/…`, above === shown ? "" : above.path, `${rest.length.toLocaleString("en-GB")} more`, rest,
    above === shown ? { rest: true, from: folder.key } : {});
  return h("div.page",
    h("div.title-row", h("h1", "Code map"), h("span.muted", "Bigger means more code. Colour shows the worst problem in the file.")),
    crumbs(folder),
    h("section.card.map", treemap(shown, { choose, more, chosen: file?.key, name: "Files by size. The list below names the files with problems." })),
    file ? fileCard(file) : folderCard(shown));
}
