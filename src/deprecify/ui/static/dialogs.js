// Search, sign-in, sharing the report, and ignoring a problem.

import { h, icon, segments, dot, toast } from "./dom.js";
import { SEVERITY, KIND, download, matches, problems, setToken, store } from "./store.js";
import { toProblem } from "./parts.js";
import { HEALTH, stock, toPackage } from "./stock.js";
import { toService } from "./pages/services.js";
import { available } from "./pages.js";

function open(label, ...children) {
  const box = h("dialog", { "aria-label": label }, children);
  box.addEventListener("click", (event) => event.target === box && box.close());
  box.addEventListener("close", () => box.remove());
  document.body.append(box);
  box.showModal();
  return box;
}

// ---- Search everything --------------------------------------------------------------

const MOST = 40;

function found(query) {
  const q = query.trim().toLowerCase(), has = (text) => text.toLowerCase().includes(q);
  const row = (href, mark, title, kind) => ({ href, mark, title, kind });
  const pages = available().filter(([, p]) => !p.hidden && has(p.title))
    .map(([id, p]) => row(`#/${id === "overview" ? "" : id}`, icon(p.icon || id), p.title, "Page"));
  const trouble = problems().filter((p) => matches(p, q))
    .map((p) => row(toProblem(p.id), dot(p.severity), p.title, `${SEVERITY[p.severity]}, ${KIND[p.kind].toLowerCase()}`));
  if (!q) return [...pages, ...trouble.slice(0, 5)];
  const services = store.report.services.filter((s) => has(s.service) || has(s.package))
    .map((s) => row(toService(s.id), icon("packages"), s.service, "Service"));
  const stocked = stock().filter((p) => has(p.name)).slice(0, 12).map((p) => row(toPackage(p.id), icon("packages"), p.name, HEALTH[p.health][0]));
  const files = [...new Set([...problems(), ...store.report.services].flatMap((p) => p.places.map((s) => s.file)))]
    .filter(has).map((file) => row(`#/problems?file=${encodeURIComponent(file)}`, icon("code"), file, "File"));
  return [...pages, ...services, ...trouble.slice(0, 20), ...stocked, ...files].slice(0, MOST);
}

export function openSearch(go) {
  if (document.querySelector("dialog[open]")) return;
  let rows = [], at = 0;
  const list = h("div.results", { id: "results", role: "listbox", "aria-label": "Results" });
  const input = h("input", {
    type: "text", placeholder: "Go to a page, package, file or problem", "aria-label": "Search everything",
    role: "combobox", "aria-expanded": "true", "aria-controls": "results", autocomplete: "off", spellcheck: "false",
  });
  const pick = (row) => { box.close(); choose(row.href, go); };
  const mark = () => {
    [...list.children].forEach((el, i) => el.setAttribute("aria-selected", String(i === at)));
    const now = list.children[at];
    input.setAttribute("aria-activedescendant", now?.id || "");
    now?.scrollIntoView({ block: "nearest" });
  };
  const show = () => {
    rows = found(input.value);
    at = 0;
    list.replaceChildren(...(rows.length ? rows.map((row, i) => h("button.row", {
      type: "button", role: "option", id: `result-${i}`, tabindex: "-1", onclick: () => pick(row),
    }, row.mark, h("span.title", row.title), h("span.muted", row.kind))) : [h("p.muted.none", "Nothing found.")]));
    mark();
  };
  input.addEventListener("input", show);
  input.addEventListener("keydown", (event) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step && rows.length) at = (at + step + rows.length) % rows.length, mark(), event.preventDefault();
    if (event.key === "Enter" && rows[at]) pick(rows[at]);
  });
  const box = open("Search everything", input, list);
  show();
  input.focus();
}

function choose(href, go) {
  const [path, file] = href.split("?file=");
  if (file) Object.assign(store, { query: decodeURIComponent(file), severity: "", kind: "" });
  go(path);
}

// ---- Ignore a problem ---------------------------------------------------------------

export function askToIgnore(p, save) {
  let days = 30;
  const reason = h("input", { type: "text", maxlength: 300, placeholder: "Why? For example: we replace this in March", "aria-label": "Reason" });
  const until = h("div");
  const showUntil = () => until.replaceChildren(segments(
    [[30, "30 days"], [90, "90 days"], [null, "It changes"]], days, (value) => { days = value; showUntil(); }, "Until"));
  showUntil();
  const ignore = async () => {
    box.close();
    await save("ignore", { problem: p.id, reason: reason.value, days }, "Ignored. It's in Settings, to show again.");
  };
  const box = open("Ignore this problem",
    h("div.head", h("h2", "Ignore this problem")), reason,
    h("p.muted.note", "Saved in deprecify.toml, in your repository, so your team sees the same list."),
    h("div.act", h("span.muted", "Until"), until, h("span.space"),
      h("button.button.quiet", { type: "button", onclick: () => box.close() }, "Cancel"),
      h("button.button.main", { type: "button", onclick: ignore }, "Ignore")));
  reason.focus();
}

// ---- Share the report ----------------------------------------------------------------

export function openShare() {
  let code = false;
  const choice = h("div");
  const show = () => choice.replaceChildren(segments([[false, "No code"], [true, "With code"]], code, (value) => { code = value; show(); }, "Code in the report"));
  show();
  const save = async (event) => {
    event.target.disabled = true;
    const name = `${store.report.repo.name}-report.html`;
    const done = await download(`page${code ? "?code=1" : ""}`, name).catch(() => false);
    box.close();
    toast(done ? `Saved as ${name}` : "The report couldn't be made");
  };
  const box = open("Share this report", h("div.head", h("h2", "Share this report")),
    h("p.muted.note", "One HTML file with everything on these pages, for a manager or a customer. It opens in any browser, and loads nothing from the web. Secret keys stay hidden."),
    h("div.act", choice, h("span.space"),
      h("button.button.quiet", { type: "button", onclick: () => box.close() }, "Cancel"),
      h("button.button.main", { type: "button", onclick: save }, "Save the file")));
}

// ---- Sign in ------------------------------------------------------------------------

export function signIn(app, again) {
  const input = h("input.field", { type: "password", autocomplete: "current-password", required: true, "aria-label": "Token or password" });
  app.replaceChildren(h("form.starting", { onsubmit: (event) => {
    event.preventDefault();
    setToken(input.value.trim());
    again();
  } }, h("h1", "Sign in"),
  h("p", "Open the link that ", h("code", "deprecify ui"), " printed in the terminal, or enter its password."),
  input, h("button.button.main", { type: "submit" }, "Open the dashboard")));
  input.focus();
}
