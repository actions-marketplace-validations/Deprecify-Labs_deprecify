// What the project is built on: every package once, how healthy it is, and what brings it in.

import { dot } from "./dom.js";
import { store } from "./store.js";

// health -> [its words, its mark, its colour]
export const HEALTH = {
  security: ["Security problem", "critical", "var(--critical)"], licence: ["Licence problem", "brand", "var(--brand)"],
  far: ["Far behind", "high", "var(--high)"], behind: ["Behind", "medium", "var(--medium)"],
  new: ["Up to date", "ok", "var(--ok)"], unused: ["Unused", "low", "var(--low)"], "": ["No problem found", "none", ""],
};
export const RESULT = {
  conflict: ["Conflict", "critical", "var(--critical)"], look: ["Needs a look", "medium", "var(--medium)"],
  allowed: ["Allowed", "ok", "var(--ok)"], "": ["Not looked up", "none", ""],
};
export const WAYS = { health: HEALTH, result: RESULT };

let report, all;
// Every row, with the rows it needs (`kids`) and the ones that need it (`by`).
export function stock() {
  if (report !== store.report) {
    report = store.report;
    all = (report.packages || []).map((row) => ({ health: "", result: "", needs: [], ...row, by: [] }));
    for (const row of all) row.kids = row.needs.map((i) => all[i]);
    for (const row of all) for (const kid of row.kids) kid.by.push(row);
  }
  return all;
}
// A report about somebody else's project doesn't judge its licences: that depends on who uses it.
export const judged = () => !store.report.public;
export const resultDot = (row) => (judged() ? dot(RESULT[row.result][1]) : null);
export const oneOf = (id) => stock().find((row) => row.id === id);
export const named = (row) => [row.name, ...(row.versions || [])].join(" ");
export const toPackage = (id, view = "chart") => `#/packages/${view}/${encodeURIComponent(id)}`;

// The shortest way from the app to a package: [the one you chose, ..., the package].
export function wayTo(row) {
  const seen = new Set([row]), todo = [[row]];
  for (const way of todo) {
    if (way[0].direct) return way;
    for (const above of way[0].by) if (!seen.has(above)) seen.add(above), todo.push([above, ...way]);
  }
  return [row];
}

export function count(rows, way) {
  const found = Object.fromEntries(Object.keys(WAYS[way]).map((name) => [name, 0]));
  for (const row of rows) found[row[way]] += 1;
  return found;
}
