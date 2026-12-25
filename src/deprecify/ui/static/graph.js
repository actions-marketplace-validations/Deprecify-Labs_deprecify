// One package in the middle: what needs it on its left, and what it needs on its right.

import { dot, h, svg } from "./dom.js";
import { whenSized } from "./charts.js";
import { HEALTH, stock, toPackage } from "./stock.js";
import { store } from "./store.js";

const MOST = 14;
const rank = Object.keys(HEALTH);
const worstFirst = (rows) => [...rows].sort((a, b) => rank.indexOf(a.health) - rank.indexOf(b.health) || (b.files || 0) - (a.files || 0));

function node(row) {
  const [words, mark] = HEALTH[row.health];
  return h("a.node", { href: toPackage(row.id, "graph"), title: row.name, "aria-label": `${row.name}. ${words}`, "data-key": `node:${row.id}` },
    dot(mark), h("span", row.name));
}

const app = (current) => h("a.node", { href: "#/packages/graph", "aria-current": current ? "true" : null, "data-key": "node:" },
  dot("brand"), h("span", store.report.repo.name));

function column(title, nodes, all) {
  const rest = all - nodes.length;
  return h("div.nodes", h("h2", title), nodes.length ? nodes : h("p.muted", "Nothing"),
    rest > 0 ? h("p.muted", `and ${rest.toLocaleString("en-GB")} more`) : null);
}

export function graph(row) {
  const right = worstFirst(row ? row.kids : stock().filter((one) => one.direct)), left = row ? worstFirst(row.by) : [];
  const first = row?.direct ? [app(false)] : [], before = [...first, ...left.slice(0, MOST - first.length).map(node)];
  const centre = row ? h("a.node", { href: toPackage(row.id, "graph"), "aria-current": "true" }, dot(HEALTH[row.health][1]), h("span", row.name)) : app(true);
  const after = right.slice(0, MOST).map(node), lines = svg("svg.lines", { "aria-hidden": "true" });
  const box = h("div.graph", lines, column("Needs it", before, left.length + first.length), h("div.nodes.now", centre), column("It needs", after, right.length));
  return whenSized(box, () => {
    const at = (el, side) => [el.offsetLeft + (side ? el.offsetWidth : 0), el.offsetTop + el.offsetHeight / 2];
    const curve = (from, to) => {
      const [x, y] = at(from, 1), [u, v] = at(to, 0), half = (u - x) / 2;
      return svg("path", { d: `M${x} ${y}C${x + half} ${y} ${u - half} ${v} ${u} ${v}` });
    };
    const flat = centre.offsetLeft > (before[0]?.offsetLeft ?? 0);
    lines.replaceChildren(...(flat ? [...before.map((el) => curve(el, centre)), ...after.map((el) => curve(centre, el))] : []));
  });
}
