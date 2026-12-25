// What the code talks to, and every date in order.

import { day, dot, h, link, plural } from "../dom.js";
import { store } from "../store.js";
import { card, empty, facts, placeList, problemRow, toProblem } from "../parts.js";

const COUNT = (n) => (n === 0 ? "today" : n > 0 ? `${plural(n, "day")} left` : `${plural(-n, "day")} ago`);
const daysTo = (date) => Math.round((Date.parse(date) - Date.parse(store.report.as_of)) / 86400000);
export const toService = (id) => `#/packages/services/${encodeURIComponent(id)}`;

const shortName = (call) => call.replace(/^(GET|POST|PUT|PATCH|DELETE|HTTP) https?:\/\//, "").split(".").slice(-2).join(".");

function serviceTable(rows) {
  return h("table", h("thead", h("tr", h("th", "Service"), h("th.roomy", "Used for"), h("th.roomy", "Your code uses"),
    h("th", "Where"), h("th", "Next deadline"))),
  h("tbody", rows.map((row) => h("tr", h("td", h("a", { href: toService(row.id) }, h("b", row.service)), h("div.muted", row.language)),
    h("td.muted.roomy", row.used_for), h("td.mono.roomy", row.uses.slice(0, 2).map(shortName).join(", ") || "Declared, never called"),
    h("td.muted.short", plural(row.count, "place")),
    h("td", dot(row.worst || "ok"), " ", row.next ? day(row.next) : row.worst ? "Already past" : "None announced")))));
}

function deadlines() {
  const { deadlines: all, as_of: today } = store.report;
  const line = (d) => h("li", h("span.when", day(d.date)), dot(d.severity), h("a", { href: toProblem(d.problem) }, d.title),
    h("span.muted", COUNT(daysTo(d.date))));
  const before = all.filter((d) => d.date < today), after = all.filter((d) => d.date >= today);
  return card("Deadlines", null, h("ol.timeline", before.map(line),
    h("li.today", h("span.when", `Today, ${day(today, false)}`), dot("brand"), h("span"), h("span")), after.map(line)));
}

export function servicePage(row) {
  const list = store.report.problems.filter((p) => row.problems.includes(p.id));
  return h("div.page", h("div.title-row", h("a.button", { href: "#/packages/services" }, "Back"), h("h1", row.service), h("span.muted", row.language)),
    h("div.two", card("Where your code uses it", h("span.muted", plural(row.count, "place")), h("div.inside",
      row.places.length ? placeList(row.places, 0) : h("p.muted", "It's declared as a package, and never called."))),
    h("div.stack", card("Problems", h("span.muted", list.length || ""), list.length ? list.map((p) => problemRow(p)) : h("p.muted.inside", "None found.")),
      card("About", null, h("div.inside", facts([["Used for", row.used_for], ["Package", row.package], ["Asks for", row.declared],
        ["Version", row.version], ["Next deadline", row.next ? day(row.next) : ""],
        ["Notices", row.notices ? link(row.notices, "Where it announces changes") : null]]))))));
}

export function services() {
  const rows = store.report.services;
  return [rows.length ? h("section.card.scroll", { tabindex: "0", "aria-label": "Services" }, serviceTable(rows))
    : empty("No known service found", "Your code doesn't use an API that Deprecify knows."), store.report.deadlines.length ? deadlines() : null];
}
