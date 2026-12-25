// Everything the project is built on: as rings, as a graph, as a list, and the services.

import { dot, h, plural, segments, space } from "../dom.js";
import { problems, store } from "../store.js";
import { card, empty, facts, problemRow } from "../parts.js";
import { ringChart } from "../ring.js";
import { graph } from "../graph.js";
import { HEALTH, WAYS, count, judged, oneOf, resultDot, stock, toPackage, wayTo } from "../stock.js";
import { servicePage, services } from "./services.js";
import { draw, go } from "../app.js";

const VIEWS = [["chart", "Chart"], ["graph", "Graph"], ["list", "List"], ["services", "Services"]];
const seen = { by: "health", zoom: [], find: "", health: null, all: false, shown: 100 };
const change = (what) => { Object.assign(seen, what); draw(); };
const toGroup = (rows) => { const found = {}; for (const row of rows) (found[row.group] ||= []).push(row); return found; };

const say = (row, way) => WAYS[way][row[way]][0];
const files = (row) => (row.files ? `Used in ${plural(row.files, "file")}` : row.direct ? "No file imports it by name" : "Brought in by another package");

// ---- The rings -------------------------------------------------------------------------

const heavy = (row) => Math.sqrt(row.files || 0) + 0.7;
const worst = (rows) => Object.keys(WAYS[seen.by]).find((name) => rows.some((row) => row[seen.by] === name)) ?? "";

// Many small ones as one slice, in the colour of the worst, but paler.
function many(key, rows, weigh) {
  const inside = Object.entries(count(rows, seen.by)).filter(([, n]) => n).map(([name, n]) => `${WAYS[seen.by][name][0]}: ${n}`).join(", ");
  return { key, label: `${rows.length.toLocaleString("en-GB")} more`, about: inside, pale: true, weight: rows.reduce((sum, row) => sum + weigh(row), 0),
    colour: WAYS[seen.by][worst(rows)][2], kids: () => [], open: { label: plural(rows.length, "package"), rows } };
}
function slice(row, above, weigh) {
  const kids = () => row.kids.filter((kid) => !kid.direct && !above.includes(kid)).map((kid) => slice(kid, [...above, row], () => 1));
  return { key: row.id, row, label: row.name, about: `${say(row, seen.by)}. ${files(row)}`, weight: weigh(row), colour: WAYS[seen.by][row[seen.by]][2], kids,
    more: (rest) => many(`more:${row.id}`, rest.map((node) => node.row), () => 1) };
}
const packs = (key, rows, weigh = heavy) => ({ kids: () => rows.map((row) => slice(row, [], weigh)), more: (rest) => many(`more:${key}`, rest.map((node) => node.row), weigh) });

function whole(rows) {
  const chosen = rows.filter((row) => row.direct), groups = toGroup(chosen.length ? chosen : rows);
  const kids = () => Object.entries(groups).map(([title, list]) => ({
    key: `group:${title}`, label: title, about: plural(list.length, "package"), colour: "", weight: list.reduce((sum, row) => sum + heavy(row), 0),
    ...packs(title, list), open: { label: title, rows: list },
  }));
  return { label: "Your app", about: plural(rows.length, "package"), kids, more: (rest) => many("more:", rest.flatMap((node) => node.open.rows), heavy) };
}

function middle(rows) {
  const last = seen.zoom.at(-1);
  if (!last) return [whole(rows), rows.filter((row) => row.direct).length < 50 && rows.some((row) => row.direct && row.kids.some((kid) => !kid.direct)) ? 3 : "groups"];
  if (last.row) return [{ ...slice(last.row, [], heavy), about: " " }, 2];
  return [{ label: last.label, about: " ", ...packs(last.label, last.rows) }, last.rows.some((row) => row.kids.length) ? 2 : 1];
}

function choose(node) {
  if (node.open) return change({ zoom: [...seen.zoom, node.open] });
  if (store.part === `chart/${node.key}` && node.row.kids.length && seen.zoom.at(-1)?.row !== node.row) return change({ zoom: [...seen.zoom, { label: node.label, row: node.row }] });
  go(toPackage(node.key));
}

function legend(rows) {
  const counts = count(rows, seen.by);
  return h("div.legend", Object.entries(WAYS[seen.by]).filter(([name]) => counts[name]).map(([name, [words, mark]]) =>
    h("a", { href: seen.by === "health" ? "#/packages/list" : "#/licences", onclick: () => Object.assign(seen, { health: name, all: true, find: "" }) },
      dot(mark), words, h("span.muted", counts[name].toLocaleString("en-GB")))));
}

function chart(rows, chosen) {
  const [root, depth] = middle(rows), way = seen.zoom;
  const back = (n) => change({ zoom: way.slice(0, n) });
  const path = way.length ? h("nav.path", { "aria-label": "Where you are" }, h("button", { type: "button", onclick: () => back(0) }, "Your app"),
    way.map((step, i) => h("button", { type: "button", "aria-current": i === way.length - 1 ? "true" : null, onclick: () => back(i + 1) }, step.label))) : null;
  return h("section.card", { "aria-label": "Chart" }, judged() || path ? h("div.head", judged() ? [h("span.muted.roomy", "Colour by"),
    segments([["health", "Health"], ["result", "Licence"]], seen.by, (by) => change({ by }), "Colour by")] : null, space(), path) : null,
  h("div.inside", ringChart(root, { depth, choose, chosen: chosen?.id, up: way.length ? () => back(way.length - 1) : null,
    name: "Your packages by group. A bigger slice is used by more of your files. The List tab has the same packages." })), legend(rows));
}

// ---- One package -------------------------------------------------------------------------

const FEW = 8;
function kin(title, rows, view) {
  if (!rows.length) return null;
  const line = (row) => h("a.kin", { href: toPackage(row.id, view) }, h("span", row.name), row.licence ? [resultDot(row), h("span.muted", row.licence)] : null);
  const box = h("div", rows.slice(0, FEW).map(line)), rest = rows.length - FEW;
  const more = h("button.button.quiet", { type: "button" }, `Show ${rest} more`);
  more.addEventListener("click", () => { box.append(...rows.slice(FEW).map(line)); more.remove(); });
  return h("section", h("h2", title), box, rest > 0 ? more : null);
}

function details(row, view) {
  const list = problems().filter((p) => (row.problems || []).includes(p.id)), way = wayTo(row).slice(0, -1);
  return h("section.card", { "aria-label": row.name }, h("div.head", h("h2", row.name), h("span.mono.muted", (row.versions || []).slice(0, 3).join(", "))),
    h("div.inside.stack", facts([["Health", [dot(HEALTH[row.health][1]), " ", HEALTH[row.health][0]]], ["Newest", row.newest],
      ["Used in", row.files ? plural(row.files, "file") : row.direct ? "No file imports it by name" : "Not by your own code"],
      ["Licence", row.licence ? h("a", { href: `#/licences/${encodeURIComponent(row.licence)}` }, resultDot(row), " ", row.licence) : "Not looked up"],
      ["You get it from", way.map((one) => one.name).join(", then ")], ["For", row.dev ? "Development only" : ""], ["Version from", row.file], ["Registry", row.private ? "A private one, so it wasn't looked up" : ""]]),
    kin("Brings in", row.kids, view), kin("Needed by", row.by, view)),
    list.length ? list.map((p) => problemRow(p)) : null,
    view === "chart" && row.kids.length && seen.zoom.at(-1)?.row !== row ? h("div.act", space(), h("button.button", { type: "button", onclick: () => change({ zoom: [...seen.zoom, { label: row.name, row }] }) }, "Zoom in")) : null);
}

function most(rows, view) {
  const used = rows.filter((row) => row.files).slice(0, 10), top = Math.max(1, ...used.map((row) => row.files));
  return card("Used the most", null, used.length ? h("div.inside.kinds.used", used.map((row) => h("a", { href: toPackage(row.id, view) },
    h("span", row.name), h("i", { style: { width: `${(row.files / top) * 100}%` } }), h("b", { title: plural(row.files, "file") }, row.files)))) : h("p.muted.inside", "No file imports a package by name."));
}

// ---- The list ----------------------------------------------------------------------------

function list(rows) {
  const some = rows.filter((row) => (seen.all || row.direct) && (seen.health === null || row.health === seen.health) && row.name.toLowerCase().includes(seen.find.trim().toLowerCase()));
  const counts = count(rows.filter((row) => seen.all || row.direct), "health");
  const line = (row) => h("tr", h("td", h("a", { href: toPackage(row.id) }, h("b", row.name)), row.dev ? h("div.muted", "For development") : null),
    h("td.mono", (row.versions || ["Not said"]).slice(0, 2).join(", "), row.versions?.length > 2 ? ` and ${row.versions.length - 2} more` : ""), h("td.mono.roomy", row.newest || ""),
    h("td.muted.short.roomy", row.files ? plural(row.files, "file") : ""), h("td.roomy", row.licence || h("span.muted", "Not looked up")), h("td", dot(HEALTH[row.health][1]), " ", HEALTH[row.health][0]));
  return h("section.card", h("div.inside.filter", h("input.field", { type: "search", value: seen.find, placeholder: "Filter by name", "aria-label": "Filter packages", "data-key": "find", oninput: (event) => change({ find: event.target.value, shown: 100 }) }),
    segments([[false, "You chose"], [true, "All"]], seen.all, (all) => change({ all, shown: 100 }), "Which packages"),
    segments([[null, "Any health"], ...Object.entries(HEALTH).filter(([name]) => counts[name] || name === seen.health).map(([name, [words, mark]]) => [name, words, mark])], seen.health, (health) => change({ health, shown: 100 }), "Health")),
  h("div.scroll", { tabindex: "0", "aria-label": "Packages" }, some.length ? h("table", h("thead", h("tr", ["Package", "Version"].map((name) => h("th", name)), h("th.roomy", "Newest"), h("th.roomy", "Used in"), h("th.roomy", "Licence"), h("th", "Health"))),
    h("tbody", some.slice(0, seen.shown).map(line))) : h("p.muted.inside", "Nothing matches.")),
  some.length > seen.shown ? h("div.act", h("span.muted", `${seen.shown} of ${some.length.toLocaleString("en-GB")}`), space(), h("button.button", { type: "button", onclick: () => change({ shown: seen.shown + 200 }) }, "Show more")) : null);
}

export function packagesPage() {
  const [first, ...rest] = store.part.split("/"), rows = stock();
  const view = VIEWS.some(([name]) => name === first) ? first : rows.length ? "chart" : "services", id = rest.join("/");
  const service = view === "services" && store.report.services.find((row) => row.id === id);
  if (service) return servicePage(service);
  const row = oneOf(id), chosen = rows.filter((one) => one.direct).length;
  const title = h("div.title-row", h("h1", "Packages"), h("span.muted", rows.length ? `${chosen.toLocaleString("en-GB")} you chose, ${(rows.length - chosen).toLocaleString("en-GB")} they bring in` : ""), space(),
    rows.length ? segments(VIEWS, view, (name) => go(`#/packages/${name}${row && name !== "services" && name !== "list" ? `/${encodeURIComponent(row.id)}` : ""}`), "View") : null);
  if (view === "services") return h("div.page", title, services());
  if (!rows.length) return h("div.page", title, empty("No packages found", "No file here names one."));
  if (view === "list") return h("div.page", title, list(rows));
  const side = h("div.stack", row ? details(row, view) : most(rows, view));
  return h("div.page", title, h("div.two.wide-left", view === "graph" ? h("section.card.inside", { "aria-label": "Graph" }, graph(row)) : chart(rows, row), side));
}
