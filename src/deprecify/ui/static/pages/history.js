// How the score moved, and what moved it.

import { day, dot, h, plural, segments } from "../dom.js";
import { KIND, SEVERITY, problem, store } from "../store.js";
import { empty, toProblem } from "../parts.js";
import { scoreLine } from "../charts.js";
import { draw } from "../app.js";

const RANGES = [[30, "30 days"], [90, "90 days"], [365, "1 year"]];
const DAY = 86400000;

// What a day changed, in a few words: its new problem, the one that went away, or a new check.
export function moved(d) {
  const say = (text, list, count) => `${text}: ${list[0].title}${count > 1 ? `, and ${count - 1} more` : ""}`;
  if (d.new_count) return say("New", d.new, d.new_count);
  if (d.gone_count) return say("Gone", d.gone, d.gone_count);
  if (d.changed_count) return say(`Now ${SEVERITY[d.changed[0].severity].toLowerCase()}`, d.changed, d.changed_count);
  return d.started?.length ? `First check of: ${d.started.map((kind) => KIND[kind].toLowerCase()).join(", ")}` : "";
}

const colour = (d) => d.new[0]?.severity || (d.gone_count ? "ok" : d.changed[0]?.severity) || "brand";

function line(word, item) {
  const text = h("span", h("b", word), ` ${item.title}`);
  return h("li", dot(word === "Gone" ? "ok" : item.severity), problem(item.id) ? h("a", { href: toProblem(item.id) }, text) : text);
}

function row(d, before) {
  const by = before ? d.score - before.score : 0, today = d.date === store.report.as_of;
  const named = d.new.length + d.gone.length + d.changed.length, all = d.new_count + d.gone_count + d.changed_count;
  const list = [...d.new.map((p) => line("New", p)), ...d.gone.map((p) => line("Gone", p)),
    ...d.changed.map((p) => line(`${SEVERITY[p.was]} to ${SEVERITY[p.severity].toLowerCase()}`, p))];
  return h("details.day", { open: today && list.length < 6 }, h("summary", dot(colour(d)),
    h("span", h("span.title", moved(d) || "First scan"), h("span.muted", today ? "Today" : day(d.date))),
    h("b", { "aria-label": `Score ${d.score}` }, by ? `${by > 0 ? "+" : "−"}${Math.abs(by)}` : "0")),
  list.length ? h("ul", list, all > named ? h("li.muted", `and ${plural(all - named, "more")}`) : null)
    : h("p.muted", before ? "Problems of this type were there before. This is the first day Deprecify looked." : `It starts at ${d.score} of 100.`));
}

export function historyPage() {
  const { days } = store.report;
  if (!days.length) return h("div.page", h("h1", "History"), empty("Nothing saved yet", "Each scan is saved on your computer, so you can see what changed."));
  const from = new Date(Date.parse(days.at(-1).date) - store.range * DAY).toISOString().slice(0, 10);
  const shown = days.map((d, i) => [d, days[i - 1]]).filter(([d, before]) => d.date >= from && (!before || moved(d) || d.score !== before.score));
  const read = h("p.muted", { role: "status" });
  return h("div.page", h("div.title-row", h("h1", "History"), h("span.muted", store.report.example ? "Made up, with real dates" : store.report.public ? "One line for each check" : "Kept on this computer"), h("span.space"),
    segments(RANGES, store.range, (range) => { store.range = range; draw(); }, "How far back")),
  h("section.card.inside", { "aria-label": "Score" }, read, scoreLine(days, store.range, 250, read, moved)),
  h("section.card", { "aria-label": "What changed" }, shown.length ? shown.reverse().map(([d, before]) => row(d, before))
    : h("p.muted.inside", "Nothing changed in this time.")));
}
