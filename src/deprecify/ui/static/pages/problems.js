// Every problem in one list, with the details beside it.

import { copyButton, day, dot, h, link, plural, segments } from "../dom.js";
import { KIND, PART, SEVERITIES, SEVERITY, call, canFix, live, matches, problems, scoreWithout, store } from "../store.js";
import { empty, facts, placeList, problemRow, toProblem } from "../parts.js";
import { askToIgnore } from "../dialogs.js";
import { toFix } from "./fix.js";
import { draw, go, save } from "../app.js";

const shown = () => problems().filter((p) => (!store.severity || p.severity === store.severity)
  && (!store.kind || p.kind === store.kind) && (!store.query || matches(p, store.query)));

function choose(change) {
  Object.assign(store, change);
  draw();
}

function filters() {
  const kinds = Object.keys(KIND).filter((kind) => problems().some((p) => p.kind === kind));
  return h("div.filters",
    h("input.field", {
      type: "search", value: store.query, placeholder: "Filter by package, file or problem", "data-key": "filter",
      "aria-label": "Filter problems", oninput: (event) => choose({ query: event.target.value }),
    }),
    segments([["", "All"], ...SEVERITIES.map((name) => [name, SEVERITY[name], name])], store.severity,
      (severity) => choose({ severity }), "Seriousness"),
    kinds.length > 1 || store.kind ? segments([["", "All types"], ...kinds.map((kind) => [kind, KIND[kind]])], store.kind,
      (kind) => choose({ kind }), "Type") : null);
}

const said = (colour, title, text) => h("div.verdict", { style: { "border-color": `var(--${colour})` } }, h("b", title), h("span.muted", text));

function verdict(p) {
  if (!p.breakable) return null;
  if (p.breaks === null) return said("medium", "Will it break? We can't tell", p.effect || "There isn't enough information. A person should check before changing it.");
  if (p.breaks) return said(p.severity, p.breaks === 1 ? "1 line of your code uses it" : `${p.breaks} lines of your code use it`, p.effect);
  return said("ok", "No break found", p.effect || "We found nothing in your code that uses what changed.");
}

// Read the old and the new package, and look for the names that this code uses.
const compared = new Map(); // "scan problem" -> what was found
function answer(p, { why, gone, looked, lines, to }) {
  if (why) return [verdict(p), h("p.muted", why)];
  if (!gone.length) return [said("ok", looked === 1 ? "The name your code uses is still there" : `All ${looked} names your code uses are still there`, `Compared with ${to}. What ${looked === 1 ? "it does" : "they do"} can still have changed, so read its release notes.`)];
  return [said("critical", `It breaks ${plural(lines, "line")} of your code`, `${plural(gone.length, "name")} that your code uses ${gone.length === 1 ? "is" : "are"} gone in ${to}.`),
    h("section", h("h2", "What is gone"), gone.map((one) => [h("p", h("code", one.name)), placeList(one.places, 0)]))];
}
function willItBreak(p) {
  const known = store.report.compared?.[p.id]; // the example's answers
  if (known) return h("div.stack", answer(p, known));
  if (!live || !Object.keys(p.upgrade || {}).length) return verdict(p);
  const key = `${store.report.scanned} ${p.id}`, box = h("div.stack");
  if (compared.has(key)) return box.append(...answer(p, compared.get(key)).filter(Boolean)), box;
  const ask = h("button.button", { type: "button", onclick: async () => {
    ask.disabled = true;
    ask.textContent = "Comparing…";
    const { ok, body } = await call("compare", { problem: p.id }).catch(() => ({ ok: false, body: { error: "The dashboard has stopped." } }));
    const found = ok ? body : { why: body.error };
    if (ok) compared.set(key, found);
    box.replaceChildren(...answer(p, found).filter(Boolean));
  } }, "Compare the two versions");
  box.append(...[verdict(p), h("div", ask)].filter(Boolean));
  return box;
}

// The public notices behind a security problem, the most serious first.
const FIRST = 6;
function notices(list) {
  const row = (n) => h("li", dot(n.severity || "medium"), h("div", link(n.url, n.title || n.id),
    h("div.muted", [n.cve || n.id, n.severity ? SEVERITY[n.severity].toLowerCase() : "not rated yet", n.date ? day(n.date) : ""].filter(Boolean).join(", "))));
  const more = h("button.button.quiet", { type: "button" }, `Show ${plural(list.length - FIRST, "more")}`);
  const box = h("ul.notices", list.slice(0, FIRST).map(row));
  more.addEventListener("click", () => { box.append(...list.slice(FIRST).map(row)); more.remove(); });
  return h("section", h("h2", list.length === 1 ? "The public notice" : `${list.length} public notices`), box, list.length > FIRST ? more : null);
}

function howToFix(p) {
  const command = p.recipes.length ? `deprecify migrate --recipe ${p.recipes[0]}` : !live && p.fixable && !canFix([p.id]) ? "deprecify ui" : "";
  return p.fix || command ? h("section", h("h2", "Fix"), p.fix ? h("p", p.fix) : null, command ? h("div.command",
    h("code", command), copyButton(command)) : null) : null;
}

function inspector(p) {
  const { now } = store.report.score;
  return h("aside.inspector", { "aria-label": p.title },
    h("div.head", dot(p.severity), h("span", SEVERITY[p.severity]), h("span.muted", KIND[p.kind]), h("span.space"),
      h("a.button.quiet.close", { href: "#/problems" }, "Close")),
    h("div.body", { "data-scroll": `inspector:${p.id}` },
      h("div", h("h1", p.title), h("p.muted", p.why)), willItBreak(p),
      p.places.length ? h("section", h("h2", "Where"), placeList(p.places)) : null,
      howToFix(p), p.notices?.length ? notices(p.notices) : null,
      facts([["About", p.subject], ["When", p.when], ...Object.entries(p.details), ["Part of the code", PART[p.part]],
        ["Score", `${now} to ${scoreWithout([p.id])} once it's fixed`], ["Source", p.source ? link(p.source, new URL(p.source).hostname) : null]])),
    live || canFix([p.id]) ? h("div.act", store.fixed[p.id] ? h("span.muted", "Fixed on ", h("span.mono", store.fixed[p.id])) : null, h("span.space"), live ? h("button.button.quiet", { type: "button", onclick: () => askToIgnore(p, save) }, "Ignore") : null,
      p.fixable ? h("a.button.main", { href: toFix([p.id]) }, "Fix it") : null) : null);
}

function arrows(event) {
  const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
  const next = step && event.target.closest(".row")?.[step > 0 ? "nextElementSibling" : "previousElementSibling"];
  if (next) next.focus(), next.click(), event.preventDefault();
}

export function problemsPage() {
  const list = shown(), open = problems().find((p) => p.id === store.part), now = open || list[0];
  if (!problems().length) return h("div.page", empty("No problems found", "Nothing that Deprecify checks is wrong in the files it read."));
  return h("div.split", { class: `split${open ? " open" : ""}`, onkeydown: (event) => {
    if (event.key === "Escape" && open) go("#/problems");
  } },
  h("div.list", { "data-scroll": "problems" }, filters(), h("div", { onkeydown: arrows },
    list.length ? list.map((p) => problemRow(p, p === now)) : h("p.muted.inside", "Nothing matches."))),
  now ? inspector(now) : null);
}
