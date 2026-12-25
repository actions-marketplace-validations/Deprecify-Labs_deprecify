// How healthy the code is, and what to do first.

import { day, h, plural } from "../dom.js";
import { KIND, problems, scoreWithout, store } from "../store.js";
import { card, empty, facts, problemRow, severityBar } from "../parts.js";
import { scoreLine } from "../charts.js";
import { moved } from "./history.js";

const FIRST = 5;

function change(days) {
  const [before, now] = days.slice(-2);
  if (!now) return "First scan";
  const by = now.score - before.score;
  return by ? `${by > 0 ? "Up" : "Down"} ${Math.abs(by)} from last scan` : "Same as last scan";
}

// The score as a sun over the horizon: the healthier the code, the higher it stands.
function sky() {
  const { now } = store.report.score;
  return h("div.sky", h("i.sun", { style: { "--height": now / 100 }, "aria-hidden": "true" }),
    h("p.score", { "aria-label": `Health score ${now} of 100` }, String(now), h("small", " of 100")),
    h("p", store.report.days.length ? change(store.report.days) : "Health score"));
}

function summary() {
  const list = problems(), worst = list.filter((p) => p.severity === "critical").length;
  const first = list.slice(0, FIRST), after = scoreWithout(first.map((p) => p.id));
  return h("section.card.summary", { "aria-label": "Health" },
    h("div", sky(), h("div.ground",
      h("div", h("p", h("b", worst ? plural(worst, "critical problem") : "Nothing critical"),
        h("span.muted", list.length ? ` of ${list.length}` : "")), severityBar(list)),
      first.length ? h("p.muted", first.length < list.length ? `Fixing the first ${first.length} brings it to ${after}.` : `Fixing ${first.length > 1 ? "them" : "it"} brings it to ${after}.`)
        : h("p.muted", "Nothing to fix."))),
    store.report.public && store.report.days.length < 2 ? parts(list) : line());
}

function line() {
  const { days } = store.report, read = h("span.muted.space", { role: "status" });
  return h("div.inside", h("div.line", h("h2", "Last 90 days"), read, h("a.button.quiet", { href: "#/history" }, "History")),
    days.length ? scoreLine(days, 90, 190, read, moved) : h("p.muted", "Scores are saved each time you open the dashboard at home."));
}

const OF = {
  code: "In its own code", tests: "Only in tests", examples: "Only in examples", docs: "Only in docs",
  dev: "Only for development", inside: "Brought in by a package",
};

// For a public project with no past yet: how much of it is in the project's own code.
function parts(list) {
  const rows = Object.keys(OF).map((part) => [part, list.filter((p) => p.part === part).length]).filter(([, n]) => n);
  const most = Math.max(1, ...rows.map(([, n]) => n));
  return h("div.inside", h("div.line", h("h2", "Where they are")),
    h("div.kinds.parts", rows.map(([part, n]) => h("div", h("span", OF[part]), h("i", { style: { width: `${(n / most) * 100}%` } }), h("b", n)))),
    h("p.muted", "The score measures upkeep on one day. It isn’t a grade: a project may keep old models or old examples on purpose, and a problem in a test counts for a quarter."));
}

function byKind() {
  const kinds = Object.keys(KIND).map((kind) => [kind, problems().filter((p) => p.kind === kind).length])
    .filter(([kind, n]) => n || store.report.checked.includes(kind));
  const most = Math.max(1, ...kinds.map(([, n]) => n));
  return h("div.kinds", kinds.map(([kind, n]) => h("a", {
    href: "#/problems", onclick: () => Object.assign(store, { kind, severity: "", query: "" }), "aria-label": `${KIND[kind]}: ${n}`,
  }, h("span", KIND[kind]), h("i", { style: { width: `${(n / most) * 100}%` } }), h("b", n))));
}

function whatWasRead() {
  const { read, services, repo } = store.report;
  const languages = Object.entries(read.languages).sort((a, b) => b[1] - a[1]).map(([name]) => name).join(", ");
  return facts([
    ["Files read", read.files.toLocaleString("en-GB")], ["Languages", languages],
    ["Services your code uses", String(services.length)], ["Packages", (read.packages || 0).toLocaleString("en-GB")],
    ["Known shutdowns checked", String(read.shutdowns)],
    ["Security list from", read.security?.made ? day(read.security.made) : ""],
    ["Commit", repo.commit.slice(0, 7)],
  ], true);
}

// What people should know before they trust "nothing found".
function warnings() {
  const { stale, security: list, unpinned } = store.report.read, said = stale ? [stale] : [];
  if (list && !list.made) said.push(`Security problems weren't checked. ${list.note}`);
  else if (list?.note || list?.old) said.push(`${list.note} The security list is from ${day(list.made)}.`.trim());
  if (list?.made && unpinned) said.push(`No file says which version of ${plural(unpinned, "package")} is used, so known security problems in ${unpinned === 1 ? "it" : "them"} can't be checked. A lockfile solves that.`);
  return said.map((text) => h("p.notice", text));
}

function unread() {
  const { unread: files } = store.report.read;
  return files.length ? h("details.card.notes", h("summary", h("b", `${plural(files.length, "file")} couldn't be read`),
    h("span.muted", "so nothing in them was checked")), h("ul", files.slice(0, 100).map((line) => h("li.mono", line)))) : null;
}

export function overview() {
  const list = problems(), { files, unread: missed } = store.report.read;
  if (!files && !list.length) return h("div.page", empty("No code here to check",
    missed.length ? "The files below couldn't be read." : "Deprecify reads Python, JavaScript, TypeScript and Java. Open the dashboard in a folder with code in one of them."), unread());
  return h("div.page", warnings(), unread(), summary(), h("div.two",
    card("Needs you now", h("a.button.quiet", { href: "#/problems" }, "All problems"),
      list.length ? list.slice(0, FIRST).map((p) => problemRow(p)) : h("p.muted.inside", `Nothing found in ${plural(files, "file")}.`)),
    h("div.stack", card("Problems by type", null, h("div.inside", byKind())), card("What was read", null, h("div.inside", whatWasRead())))));
}
