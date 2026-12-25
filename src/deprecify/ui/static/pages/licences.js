// What each licence lets you do and asks of you, for the way your app is used.

import { dot, h, plural, segments, space, toast } from "../dom.js";
import { download, live, store } from "../store.js";
import { card, empty, facts } from "../parts.js";
import { countRing } from "../ring.js";
import { RESULT, count, judged, resultDot, stock, toPackage, wayTo } from "../stock.js";
import { draw, save } from "../app.js";

const PEOPLE = { team: "Only my team", website: "People on our website", install: "People who install it" };
const RULE = { "": "Automatic", allow: "Allow", review: "Review", block: "Block" };
const ORDER = ["conflict", "look", "allowed"];
const view = { result: "", find: "", shown: 100, row: "" };
const change = (what) => { Object.assign(view, what); draw(); };
const toLicence = (name) => `#/licences/${encodeURIComponent(name)}`;

function question({ audience, chosen }) {
  const pick = (value) => save("licences", { audience: value }, "Saved in deprecify.toml");
  return h("section.card.inside.question", h("h2", "Who uses your app?"), live
    ? segments(Object.entries(PEOPLE), audience, pick, "Who uses your app?") : h("span", PEOPLE[audience]),
  chosen ? null : h("span.muted", live ? "This is our guess. Pick the right one." : "This is a guess."));
}

async function notices() {
  try {
    toast((await download("notices", "NOTICES.txt")) ? "Saved as NOTICES.txt" : "The file couldn't be made");
  } catch {
    toast("The dashboard has stopped. Is deprecify ui still running?");
  }
}

const from = (row) => (row.direct ? "You" : wayTo(row)[0].name);

function table(rows, now) {
  const some = rows.filter((row) => (!view.result || row.result === view.result) && `${row.name} ${row.licence}`.toLowerCase().includes(view.find.trim().toLowerCase()));
  const last = judged() ? h("th", "Result") : null;
  const line = (row) => h("tr", { "aria-current": row.licence === now && row.id === view.row ? "true" : null }, h("td", h("a", { href: toLicence(row.licence), onclick: () => { view.row = row.id; if (row.licence === now) draw(); }, "data-key": `licence:${row.id}` }, h("b", row.name))),
    h("td", row.licence), h("td.muted.roomy", from(row)), judged() ? h("td.short", resultDot(row), " ", RESULT[row.result][0]) : null);
  return h("section.card", h("div.inside.filter", h("input.field", { type: "search", value: view.find, placeholder: "Filter by package or licence", "aria-label": "Filter licences", "data-key": "licence-find", oninput: (event) => change({ find: event.target.value, shown: 100 }) }),
    judged() ? segments([["", "All"], ...ORDER.map((name) => [name, RESULT[name][0], RESULT[name][1]])], view.result, (result) => change({ result, shown: 100 }), "Result") : null),
  some.length ? h("div.scroll", h("table", h("thead", h("tr", h("th", "Package"), h("th", "Licence"), h("th.roomy", "Brought in by"), last)),
    h("tbody", some.slice(0, view.shown).map(line)))) : h("p.muted.inside", "Nothing matches."),
  some.length > view.shown ? h("div.act", h("span.muted", `${view.shown} of ${some.length.toLocaleString("en-GB")}`), space(), h("button.button", { type: "button", onclick: () => change({ shown: view.shown + 200 }) }, "Show more")) : null);
}

function summary(rows) {
  const counts = count(rows, "result");
  return h("section.card.inside.tally", countRing(ORDER.map((name) => [RESULT[name][2], counts[name]]), rows.length.toLocaleString("en-GB"), rows.length === 1 ? "package" : "packages"),
    h("div", ORDER.map((name) => h("button", { type: "button", onclick: () => change({ result: name, shown: 100 }) }, dot(RESULT[name][1]), h("span", RESULT[name][0]), h("b", counts[name].toLocaleString("en-GB"))))));
}

function about(name, rows) {
  const says = store.report.licences.asks[name], mine = rows.filter((row) => row.licence === name);
  if (!says) return null;
  const places = [mine.slice(0, 5).map((row, i) => [i ? ", " : "", h("a", { href: toPackage(row.id) }, row.name)]), mine.length > 5 ? ` and ${(mine.length - 5).toLocaleString("en-GB")} more` : ""];
  const strict = ORDER.find((result) => mine.some((row) => row.result === result)) || says.result;
  return card(name === "Unknown" ? "No licence found" : name, judged() ? [dot(RESULT[strict][1]), RESULT[strict][0]] : null, h("div.inside.stack",
    facts([["Kind", says.kind], ["You can", says.can], ["You must", says.must], ["Found in", places]]),
    live ? h("section", h("h2", "Your rule"), segments(Object.entries(RULE), says.rule || "", (rule) => save("licences", { licence: name, rule }, "Saved in deprecify.toml"), "Your rule"))
      : says.rule ? h("p", `Your rule: ${RULE[says.rule]}`) : null));
}

export function licencesPage() {
  const rows = stock().filter((row) => row.licence).sort((a, b) => ORDER.indexOf(a.result) - ORDER.indexOf(b.result)), all = store.report.licences;
  const title = h("div.title-row", h("h1", "Licences"), h("span.muted", judged() ? "A guide, not legal advice" : "What each package says. A guide, not legal advice"), space(), live && rows.length ? h("button.button", { type: "button", onclick: notices }, "Notices file") : null);
  if (!rows.length) return h("div.page", title, empty("No licences to show", stock().length ? "They haven't been looked up. That's a switch in Settings, and it needs the internet once." : "No file here names a package."));
  const now = all.asks[store.part] ? store.part : rows[0].licence, missed = stock().length - rows.length;
  return h("div.page", title, judged() ? question(all) : null, missed ? h("p.notice", `${plural(missed, "package")} couldn't be looked up, so ${missed === 1 ? "it isn't" : "they aren't"} here.`) : null,
    h("div.two.wide-left", table(rows, now), h("div.stack", judged() ? summary(rows) : null, about(now, rows))));
}
