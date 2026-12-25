// Fix it: the change for one problem or several, what the tests say, and saving it to a branch.
// The server makes the change on a copy. This page asks how far it is, and draws what it has.

import { copyButton, dot, h, link, plural, segments, space, toast } from "../dom.js";
import { NeedToken, call, canFix, live, problem, recorded, store } from "../store.js";
import { card, empty, toProblem } from "../parts.js";
import { diffCard } from "../diff.js";
import { openPullRequest } from "./pull-request.js";
import { draw, go } from "../app.js";

export const toFix = (ids) => `#/fix/${encodeURIComponent(ids.join(" "))}`;

let now = null; // the fix as the server last described it, or null
let asked = ""; // the problems it was asked for
let picked = {}; // retired model -> the new one a person chose
let timer;

const working = () => now?.state === "working";

// The example on the website: the same answers, from when its fixes were made.
function answered(path) {
  const made = recorded(asked.split(" "));
  return path === "fix" ? made : path === "fix/save" ? { ...made, saved: made.save } : {};
}

// Send something to /api/fix. Shows what went wrong, and gives null then.
async function send(path, body) {
  if (!live) return answered(path);
  try {
    const { ok, body: said } = await call(path, body);
    if (ok) return said;
    toast(said.error || "That didn't work");
  } catch (error) {
    toast(error instanceof NeedToken ? "Sign in again first" : "The dashboard has stopped. Is deprecify ui still running?");
  }
  return null;
}

async function follow(first) {
  clearTimeout(timer);
  const said = first || await send("fix");
  if (!said) return;
  const before = now;
  now = said.state === "none" ? null : said;
  if (store.page === "fix") show(before);
  if (working()) timer = setTimeout(follow, 700);
}

// Draws the page again, or only the line that says what's happening when nothing else changed:
// a file somebody opened stays open.
function show(before) {
  const box = document.querySelector(".tests"), same = before && now && before.files.length === now.files.length;
  if (box && same && before.state === "working" && working()) box.replaceWith(tests());
  else draw();
}

// A fix that this server made already, for the same problems in the same commit, is shown again.
async function open(ids) {
  asked = ids.join(" ");
  const said = await send("fix");
  if (said?.problems?.join(" ") === asked && said.commit === store.report.repo.commit) follow(said);
  else begin(ids);
}

async function begin(ids) {
  asked = ids.join(" ");
  now = { state: "working", step: "Starting", files: [], title: "" };
  draw();
  const said = await send("fix", { problems: ids, picked });
  if (said) follow(said);
  else now = null, asked = "", go("#/problems");
}

async function discard() {
  clearTimeout(timer);
  const back = now?.problems?.[0];
  await send("fix/discard", {});
  now = null, asked = "", picked = {};
  go(back ? toProblem(back) : "#/problems");
}

async function keep() {
  const said = await send("fix/save", {});
  if (!said) return;
  now = said;
  for (const id of said.problems) store.fixed[id] = said.saved.branch;
  draw();
  document.querySelector("main").scrollTo({ top: 0 });
}

async function download() {
  const said = await send("fix/patch");
  if (!said) return;
  const url = URL.createObjectURL(new Blob([said.patch], { type: "text/x-patch" }));
  h("a", { href: url, download: "deprecify.patch" }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ---- Before it starts: which model? -------------------------------------------------

function choose(ids, choices) {
  for (const [old, several] of choices) picked[old] ||= several[0];
  const row = ([old, several, by]) => h("div.setting", h("div", h("code", old), h("p.muted", `${by} names ${several.length === 1 ? "this one" : "these"} instead`)),
    segments(several.map((name) => [name, name]), picked[old], (name) => { picked[old] = name; draw(); }, `Instead of ${old}`));
  return h("div.page.narrow", heading(ids, choices.length === 1 ? "Choose the new model" : "Choose the new models"),
    h("section.card", choices.map(row)),
    h("p.muted", "They can differ in price, speed and what they accept. Your provider's page has the details."),
    h("div.bottom", h("span", "Nothing changes yet."), space(),
      h("button.button.main", { type: "button", onclick: () => begin(ids) }, "Show the change")));
}

// ---- The change ---------------------------------------------------------------------

const heading = (ids, title) => h("div.title-row",
  h("a.button", { href: ids.length === 1 ? toProblem(ids[0]) : "#/plan" }, "Back"), h("h1", title));

function counts(file) {
  return h("span.counts", h("ins", `+${file.added}`), " ", h("del", `−${file.removed}`));
}

const VERDICT = { passed: ["ok", "Your tests pass"], broken: ["critical", "It breaks your tests"], "not tested": ["medium", "Not tested"] };

function tests() {
  if (working()) return h("div.tests", { role: "status" }, h("b", h("i.spin", { "aria-hidden": "true" }), now.step), h("p.muted", "This can take a few minutes the first time."));
  const { state, why, before, after, broke, output } = now.tests, [colour, title] = VERDICT[state];
  const row = (name, text) => text ? h("div.line-row", h("span.muted", name), h("span", text)) : null;
  return h("div.tests", { role: "status" }, h("b", dot(colour), title), row("Before", before), row("After", after), h("p.muted", why),
    broke.length ? h("details", h("summary", plural(broke.length, "test")), h("ul", broke.slice(0, 50).map((name) => h("li.mono", name)))) : null,
    output ? h("details", h("summary", "What the tools said"), h("pre.code", output)) : null);
}

function overviewCard() {
  const { files } = now, sum = (key) => files.reduce((n, file) => n + file[key], 0);
  return h("section.card.aside", h("div.head", h("h2", files.length ? plural(files.length, "file") : "No file yet"), space(),
    files.length ? counts({ added: sum("added"), removed: sum("removed") }) : null),
  h("div.files", files.map((file, i) => h("button", { type: "button", onclick: () => {
    const box = document.getElementById(`file-${i}`);
    box.open = true;
    box.scrollIntoView({ block: "start" });
  } }, h("span.mono", file.file), counts(file)))), tests(),
  now.unsaved ? h("p.muted.inside", `${plural(now.unsaved, "file")} with unsaved work ${now.unsaved === 1 ? "isn't" : "aren't"} part of this.`) : null);
}

const where = ([first, ...rest]) => `In ${first.file}, line ${first.line}${rest.length ? `, and ${plural(rest.length, "more place")}` : ""}.`;
const linked = (text) => text.split(/(https:\/\/\S+)/).map((part) => part.startsWith("https://") ? link(part, new URL(part).hostname) : part);

// What a person still has to do: commands to run, lines to look at, problems that stay.
function leftOver() {
  const left = Object.entries(now.left || {}), notes = now.notes || [], hand = now.hand || [];
  if (working() || !(left.length || notes.length || hand.length)) return null;
  return card("For you to do", null, h("ul.todo",
    hand.map((item) => h("li", h("span", "Update ", h("span.mono", item.file), " yourself"), h("div.command", h("code", item.command), copyButton(item.command)),
      now.said?.[item.file] ? h("details", h("summary", "Why Deprecify couldn't"), h("pre.code", now.said[item.file])) : null)),
    left.map(([id, still]) => h("li", h("b", `Still there: ${problem(id)?.title || id}`), h("span.muted", still.by
      ? `${still.by} brings it in and has to move first.` : where(still.places)))),
    notes.map((note) => h("li", h("span", h("span.mono", `${note.file}:${note.line}`), note.more ? h("span.muted", ` and ${note.more} more`) : null), h("span.muted", linked(note.message))))));
}

function bottom() {
  const quiet = (text, onclick) => h("button.button.quiet", { type: "button", onclick }, text);
  const main = (text, onclick) => h("button.button.main", { type: "button", onclick }, text);
  if (now.saved) return h("div.bottom", h("span", "Your own branch wasn't touched."), space(), main("Done", discard));
  if (working()) return h("div.bottom", h("span", "Your files haven't changed."), space(), quiet("Discard", discard),
    now.files.length && !now.stopped ? h("button.button", { type: "button", onclick: async () => follow(await send("fix/skip-tests", {})) }, "Skip the tests") : null);
  const broken = now.tests.state === "broken";
  const act = !now.files.length ? null : broken && now.git ? h("button.button", { type: "button", onclick: keep }, "Save it anyway")
    : now.git ? main("Save to a new branch", keep) : main("Download the patch", download);
  return h("div.bottom", h("span", now.git ? `${broken ? "This breaks your tests. " : ""}Your files haven't changed.` : "This folder has no Git, so the change comes as a file for git apply."),
    space(), quiet("Discard", discard), act);
}

export function fixPage() {
  const ids = store.part.split(" ").filter(problem);
  if (!canFix(ids) && !live) return h("div.page", empty("Fix it works on your own computer", "Run ", h("code", "deprecify ui"), " in your project to use it."));
  if (!ids.length) return h("div.page", empty("Nothing to fix here", "The last scan has no problem like this. ", h("a", { href: "#/problems" }, "See all problems")));
  if (asked !== ids.join(" ")) {
    now = null;
    const choices = !live ? [] : ids.map(problem).flatMap((p) => Object.entries(p.options || {}).map(([old, several]) => [old, several, p.subject]));
    if (choices.length) return choose(ids, choices);
    setTimeout(() => open(ids));
  }
  if (!now) return h("div.page", heading(ids, "Fix it"));
  const title = now.title || problem(ids[0]).title;
  if (["nothing", "failed"].includes(now.state)) return h("div.page", heading(ids, title),
    empty(now.state === "failed" ? "The fix didn't work" : "No change made", now.error), leftOver(), h("div.bottom", h("span", "Your files haven't changed."), space(),
      h("button.button", { type: "button", onclick: () => begin(ids) }, "Try again")));
  return h("div.page.fix", heading(ids, title), now.saved ? openPullRequest(now) : null,
    h("div.change", overviewCard(), h("div.stack", now.files.map((file, i) => diffCard(file, i, counts(file))))), leftOver(), bottom());
}
