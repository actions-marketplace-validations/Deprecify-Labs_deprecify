// What the page knows: the report, where it came from, and what the person has chosen.
// A live dashboard asks the server that `deprecify ui` runs. With ?report=/some/file.json, or a
// report placed inside the page, it shows that saved report instead, and nothing can be changed.

const TOKEN = "deprecify-token";
const asked = new URLSearchParams(location.search).get("report") || "";
const inside = document.getElementById("saved-report");
const file = /^\/(?!\/)[\w./-]+\.json$/.test(asked) ? asked : ""; // only a file of this same site

export const served = !file && !inside; // `deprecify ui` runs behind this page
export let live = served; // things can change: false when the server shows a saved report
export const setLive = (value) => { live = value; };
export const store = {
  report: null, status: null, page: "overview", part: "",
  query: "", severity: "", kind: "", tab: "", range: 90,
  settings: { colours: "light" }, open: false,
  fixed: {}, // problem id -> the branch its fix was saved on
};

export class NeedToken extends Error {}

export function takeToken() {
  const found = location.hash.match(/token=([\w-]+)/);
  if (!found) return;
  sessionStorage.setItem(TOKEN, found[1]);
  history.replaceState(null, "", `${location.pathname}${location.search}#/`);
}
export const setToken = (value) => sessionStorage.setItem(TOKEN, value);

// call("report") reads; call("ignore", {...}) changes something. Gives { ok, status, body }.
export async function call(path, body, method = body === undefined ? "GET" : "POST") {
  const headers = { Authorization: `Bearer ${sessionStorage.getItem(TOKEN) || ""}` };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const sent = body === undefined ? undefined : JSON.stringify(body);
  const response = await fetch(`/api/${path}`, { method, headers, body: sent, cache: "no-store" });
  if (response.status === 401) throw new NeedToken();
  return { ok: response.ok, status: response.status, body: await response.json() };
}

// Save a file that the server makes: download("notices", "NOTICES.txt")
export async function download(path, name) {
  const response = await fetch(`/api/${path}`, { headers: { Authorization: `Bearer ${sessionStorage.getItem(TOKEN) || ""}` }, cache: "no-store" });
  if (!response.ok) return false;
  const made = document.createElement("a");
  made.href = URL.createObjectURL(await response.blob());
  made.download = name;
  made.click();
  setTimeout(() => URL.revokeObjectURL(made.href), 1000);
  return true;
}

export async function savedReport() {
  if (inside) return JSON.parse(inside.textContent);
  const response = await fetch(file);
  if (!response.ok) throw new Error(`${file}: ${response.status}`);
  return response.json();
}

// ---- What the report says -----------------------------------------------------------

export const SEVERITIES = ["critical", "high", "medium", "low"];
export const SEVERITY = { critical: "Critical", high: "High", medium: "Medium", low: "Low" };
export const KIND = {
  shutdown: "Shutdown", security: "Security", code: "Your code",
  outdated: "Outdated", licence: "Licence", unused: "Unused",
};
export const PART = {
  code: "", tests: "only in tests", examples: "only in examples", docs: "only in docs",
  dev: "only for development", inside: "brought in by another package",
};

export const problems = () => store.report.problems;
// New since the day before, by the days saved on this computer.
export function isNew(p) {
  const last = store.report.days.at(-1);
  return last?.date === store.report.as_of && (last.new || []).some((n) => n.id === p.id);
}
// The website's example carries fixes that were made before: { "problem ids": the fix }.
export const recorded = (ids) => (live ? null : store.report.fixes?.[ids.join(" ")]);
export const canFix = (ids) => (live || Boolean(recorded(ids))) && ids.length > 0;
export const problem = (id) => problems().find((p) => p.id === id);

// The score with some problems gone: the same sum as deprecify/audit/score.py.
export function scoreWithout(ids) {
  const gone = new Set(ids), spent = {};
  for (const p of problems()) if (!gone.has(p.id)) spent[p.severity] = (spent[p.severity] || 0) + p.cost;
  const limits = store.report.score.limits;
  const points = Object.entries(spent).reduce((sum, [name, n]) => sum + Math.min(n, limits[name] ?? Infinity), 0);
  return points > 0 ? Math.min(99, Math.max(1, Math.round(100 * Math.exp(-points / 100)))) : 100;
}

export function impact(p) {
  if (!p.breakable) return "";
  if (p.breaks === null) return "break unknown";
  if (p.breaks === 0) return "no break found";
  return `${p.breaks} ${p.breaks === 1 ? "line uses" : "lines use"} it`;
}

export const matches = (p, query) =>
  `${p.title} ${p.subject} ${KIND[p.kind]} ${p.places.map((s) => `${s.file} ${s.what}`).join(" ")}`
    .toLowerCase().includes(query.trim().toLowerCase());

export function placeLink(place) {
  const { url, commit } = store.report.repo;
  if (live || !url.startsWith("https://github.com/") || !commit) return "";
  return `${url}/blob/${commit}/${place.file.split("/").map(encodeURIComponent).join("/")}#L${place.line}`;
}
