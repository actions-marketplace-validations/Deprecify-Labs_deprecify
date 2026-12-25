// The order to fix things in: what fails first, then what is quick, then what needs thought.

import { h, plural, space } from "../dom.js";
import { canFix, problems, scoreWithout, store } from "../store.js";
import { empty, problemRow } from "../parts.js";
import { toFix } from "./fix.js";

const failing = (p) => p.when === "Remove it" || (p.kind === "shutdown" && p.severity === "critical");
const quick = (p) => p.fixable && p.breaks === 0;

const STEPS = [
  { title: "Stop what is failing", about: "It's off already, it stops within 30 days, or it's harmful.", take: failing, together: true },
  { title: "Take the quick fixes", about: "Deprecify can make these changes, and it found no break.", take: quick, together: true },
  { title: "Make the bigger changes", about: "One at a time: these can change how your code works.", take: (p) => p.fixable },
  { title: "Decide by hand", about: "There is no ready fix. Someone who knows the app should choose.", take: () => true },
];

// Every problem goes into the first step that takes it.
function split() {
  const rest = [...problems()];
  return STEPS.map((step) => {
    const mine = rest.filter(step.take);
    for (const p of mine) rest.splice(rest.indexOf(p), 1);
    return { ...step, list: mine };
  }).filter((step) => step.list.length);
}

const SHOWN = 5;

function section(step, i, gone) {
  const ready = step.list.filter((p) => p.fixable), start = step.together ? ready : ready.slice(0, 1);
  for (const p of step.list) gone.push(p.id);
  const after = scoreWithout(gone), rest = step.list.length - SHOWN;
  const work = !ready.length ? "Needs a person" : ready.length === step.list.length ? plural(ready.length, "fix").replace("fixs", "fixes") + " ready"
    : `${ready.length} of ${step.list.length} have a fix ready`;
  const list = h("div", step.list.slice(0, SHOWN).map((p) => problemRow(p)));
  const more = h("button.button.quiet.more", { type: "button" }, `Show ${plural(rest, "more")}`);
  more.addEventListener("click", () => { list.append(...step.list.slice(SHOWN).map((p) => problemRow(p))); more.remove(); });
  return h("li.step", h("span.number", { "aria-hidden": "true" }, i + 1), h("section.card",
    h("div.head", h("h2", step.title), h("span.muted.roomy", work), space(),
      canFix(start.map((p) => p.id)) ? h("a.button", { href: toFix(start.map((p) => p.id)), "aria-label": `Start: ${step.title}` }, step.together || ready.length === 1 ? "Start" : "Start with the first") : null),
    h("p.muted.inside", step.about), list, rest > 0 ? more : null,
    h("div.after", h("span", "Score after"), h("b", after), h("span.meter", h("i", { style: { width: `${after}%` } })))));
}

export function planPage() {
  if (!problems().length) return h("div.page", empty("Nothing to fix", "Deprecify found no problems in the files it read."));
  const gone = [], { now } = store.report.score;
  return h("div.page.narrow", h("div.title-row", h("h1", "Fix plan"), h("span.muted", `${plural(problems().length, "problem")}. The score is ${now} today.`)),
    h("ol.plan", split().map((step, i) => section(step, i, gone))));
}
