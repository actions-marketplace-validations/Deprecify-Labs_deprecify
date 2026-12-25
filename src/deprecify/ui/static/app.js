// The Deprecify dashboard. Plain JavaScript: no build step, no dependencies, nothing from the web.
//   dom.js      builds elements, and never HTML from strings
//   store.js    the report, the server's API, and what the person has chosen
//   parts.js    pieces that several pages share, such as a problem's row
//   dialogs.js  search, sign-in, sharing, and ignoring a problem
//   charts.js   the drawings
//   pages/      one file for each page

import { h, icon, space, toast, ago } from "./dom.js";
import { NeedToken, call, live, problems, savedReport, served, setLive, store, takeToken } from "./store.js";
import { openSearch, openShare, signIn } from "./dialogs.js";
import { stopDrawing } from "./charts.js";
import { PAGES, available } from "./pages.js";

const app = document.getElementById("app");
let polling, frame, main;

export function go(hash) {
  if (location.hash === hash) draw();
  else location.hash = hash;
}

function menu() {
  const entry = ([id, page]) => h("a.entry", {
    href: `#/${id === "overview" ? "" : id}`, title: page.title, "aria-label": page.title,
    "aria-current": id === (PAGES[store.page].under || store.page) ? "page" : null,
  }, icon(page.icon || id), h("span", page.title), id === "problems" ? h("em", problems().length) : null);
  const pages = available().filter(([, page]) => !page.hidden && !page.last);
  const last = available().filter(([, page]) => page.last);
  return h("nav.menu", { "aria-label": "Pages" },
    h("a.home", { href: "#/", "aria-label": "Deprecify, overview" },
      h("img", { src: "assets/icon.svg", alt: "", width: 26, height: 26 }), h("span", "Deprecify")),
    pages.map(entry), h("div.last", last.map(entry)));
}

function top() {
  const { repo, scanned } = store.report, scanning = store.status?.state === "scanning";
  return h("header.top",
    h("b.name", { title: store.status?.root }, repo.name),
    repo.branch ? h("span.muted.wide", repo.branch) : null,
    h("span.muted.wide", { role: "status" }, scanning ? store.status.step || "Scanning…" : `Scanned ${ago(scanned)}`),
    store.report.example ? h("span.muted.wide", { title: "The code is made up. The packages, their problems and the dates are real." }, "Example project") : null,
    space(),
    h("button.button.quiet", { type: "button", onclick: () => openSearch(go), "aria-label": "Search everything" },
      icon("search"), h("span.roomy", "Search"), h("kbd.roomy", /Mac/.test(navigator.platform) ? "⌘K" : "Ctrl K")),
    live ? h("button.button.quiet", { type: "button", onclick: openShare, "aria-label": "Share this report" }, icon("share"), h("span.roomy", "Share")) : null,
    live ? h("button.button", { type: "button", disabled: scanning, onclick: rescan }, "Scan again") : null);
}

// Draw the whole page again. What had focus, and how far each list was scrolled, stay.
export function draw() {
  if (!store.report) return;
  const focused = document.activeElement?.dataset?.key;
  const caret = document.activeElement?.selectionStart;
  const scrolls = [...document.querySelectorAll("[data-scroll]")].map((el) => [el.dataset.scroll, el.scrollTop]);
  stopDrawing();
  const page = PAGES[store.page] || PAGES.overview;
  document.documentElement.dataset.theme = store.settings.colours;
  document.title = `${page.title} · ${store.report.repo.name} · Deprecify`;
  main = h("main", { tabindex: "-1", "data-scroll": store.page });
  frame = h("div.frame", menu(), h("div.column", top(), main));
  app.replaceChildren(frame);
  main.append(page.draw());
  for (const [key, y] of scrolls) for (const el of document.querySelectorAll("[data-scroll]"))
    if (el.dataset.scroll === key) el.scrollTop = y;
  const again = focused && document.querySelector(`[data-key="${CSS.escape(focused)}"]`);
  if (again) {
    again.focus({ preventScroll: true });
    if (typeof caret === "number" && again.setSelectionRange) again.setSelectionRange(caret, caret);
  }
}

// #/problems/shutdown:openai-gpt-4 -> the page "problems", and its part
function route(first) {
  const [page, ...rest] = location.hash.replace(/^#\/?/, "").split("/");
  const moved = store.page !== (page || "overview");
  store.page = PAGES[page] ? page : "overview";
  store.part = decodeURIComponent(rest.join("/"));
  draw();
  if (moved && !first && main) main.focus({ preventScroll: true });
}

function message(title, ...text) {
  store.report || app.replaceChildren(h("div.starting", h("h1", title), h("p", text)));
}

async function load() {
  clearTimeout(polling);
  try {
    const { status, body } = await call("report");
    const now = status === 200 ? body.status : body;
    const finished = store.status?.finished !== now.finished;
    const changed = now.state !== store.status?.state;
    store.status = now;
    setLive(now.live);
    if (now.state === "scanning") polling = setTimeout(load, 700);
    if (now.state === "scanning" && store.report) document.querySelector(".top [role=status]")?.replaceChildren(now.step || "Scanning…");
    if (status === 200 && (finished || !store.report)) {
      const again = store.report && now.state === "ready";
      store.report = body;
      route(!again);
      if (again) toast(now.error ? "The scan failed" : "Scanned again");
    } else if (status === 200) {
      if (changed) draw();
      if (now.state === "failed" && changed) toast(`The scan failed. ${now.error}`);
    } else if (status === 202) message("Reading your code", now.root, h("br"), now.step);
    else message("The scan failed", now.error || "No reason was given.");
  } catch (error) {
    if (error instanceof NeedToken) return signIn(app, load);
    if (store.report) toast("The dashboard has stopped. Is deprecify ui still running?");
    else message("Can't reach the dashboard", "Is deprecify ui still running in the terminal?");
  }
}

async function rescan() {
  const { body } = await call("rescan", {});
  store.status = { ...store.status, ...body, finished: store.status?.finished };
  draw();
  polling = setTimeout(load, 500);
}

// Change something on the server, then show the result: save("ignore", {...}, "Ignored")
export async function save(path, body, said) {
  try {
    const result = await call(path, body);
    if (!result.ok) return toast(result.body.error || "That didn't work"), false;
    store.report = (await call("report")).body;
    draw();
    if (said) toast(said);
    return true;
  } catch (error) {
    if (error instanceof NeedToken) signIn(app, load);
    else toast("The dashboard has stopped. Is deprecify ui still running?");
    return false;
  }
}

async function start() {
  if (!served) {
    try {
      store.report = await savedReport();
      return route(true);
    } catch {
      return message("This report can't be opened", "It's missing, or it isn't a Deprecify report.");
    }
  }
  takeToken();
  try {
    store.settings = (await call("settings")).body;
  } catch { /* load() asks for the password */ }
  load();
}

addEventListener("hashchange", () => (location.hash.includes("token=") ? start() : store.report && route()));
addEventListener("keydown", (event) => {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k" && store.report) {
    event.preventDefault();
    openSearch(go);
  }
});
start();
