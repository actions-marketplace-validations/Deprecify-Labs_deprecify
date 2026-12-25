// Boxes inside a box: each as big as its share of the code. Folders that are big enough show
// what is in them, and boxes too small to click are put together in one.

import { h } from "./dom.js";
import { whenSized } from "./charts.js";

const HEAD = 25, GAP = 2, LEAST = 620; // LEAST: the smallest box, in square pixels
const OPENS = { width: 150, height: 96 };

// Rows of boxes, each row as close to squares as it can be. Gives [[node, x, y, width, height], ...].
function squares(nodes, x, y, width, height) {
  const list = nodes.filter((node) => node.size).sort((a, b) => b.size - a.size), found = [];
  let scale = (width * height) / list.reduce((sum, node) => sum + node.size, 0);
  const worst = (row, side) => {
    const area = row.reduce((sum, node) => sum + node.size, 0) * scale, thick = area / side;
    return Math.max(...row.map((node) => { const long = (node.size * scale) / thick; return Math.max(long / thick, thick / long); }));
  };
  while (list.length) {
    const side = Math.min(width, height), row = [list.shift()];
    while (list.length && worst([...row, list[0]], side) <= worst(row, side)) row.push(list.shift());
    const thick = (row.reduce((sum, node) => sum + node.size, 0) * scale) / side;
    let at = 0;
    for (const node of row) {
      const long = (node.size * scale) / thick;
      found.push(width >= height ? [node, x, y + at, thick, long] : [node, x + at, y, long, thick]);
      at += long;
    }
    if (width >= height) x += thick, width -= thick;
    else y += thick, height -= thick;
  }
  return found;
}

// The boxes that are too small, as one node made by more(nodes).
function gathered(nodes, area, more) {
  const all = nodes.reduce((sum, node) => sum + node.size, 0), big = nodes.filter((node) => (node.size / all) * area >= LEAST);
  const rest = nodes.filter((node) => !big.includes(node));
  return rest.length > 1 ? [...big, more(rest)] : nodes;
}

// root and every node: { key, label, about, size, colour, kids: [node, ...] or null }.
export function treemap(root, { choose, chosen, more, name }) {
  const box = h("div.boxes", { role: "group", "aria-label": name });
  const paint = (width) => {
    const height = Math.round(Math.max(340, Math.min(width * 0.45, 620))), tiles = [];
    const place = (node, x, y, w, hi) => {
      const open = node.kids && w >= OPENS.width && hi >= OPENS.height, text = w > 46 && hi > 22;
      const two = hi > 46 && w > 80 && node.note;
      const tile = h("button", {
        type: "button", class: open ? "box folder" : text ? "box" : "box bare", tabindex: tiles.length ? "-1" : "0", title: `${node.path || node.label}. ${node.about}`,
        "aria-label": `${node.path || node.label}. ${node.about}`, "aria-pressed": node.kids ? null : String(node.key === chosen), "data-key": `box:${node.key}`, onclick: () => choose(node),
        style: { left: `${x}px`, top: `${y}px`, width: `${Math.max(1, w - GAP)}px`, height: `${Math.max(1, hi - GAP)}px`,
          ...(node.colour && !open ? { background: `color-mix(in srgb, var(--${node.colour}) 34%, var(--card))` } : {}) },
      }, text ? h("span", node.label) : null, two && !open ? h("span", node.note) : null);
      tiles.push(tile);
      if (open) lay(node, x + 3, y + HEAD, w - GAP - 5, hi - HEAD - GAP - 2);
    };
    const lay = (node, x, y, w, hi) => {
      for (const one of squares(gathered(node.kids, w * hi, (rest) => more(node, rest)), x, y, w, hi)) place(...one);
    };
    lay(root, 0, 0, width + GAP, height + GAP);
    box.style.height = `${height}px`;
    box.replaceChildren(...tiles);
    box.onkeydown = (event) => {
      const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key], now = tiles.indexOf(event.target);
      if (step && now >= 0) event.preventDefault(), tiles[(now + step + tiles.length) % tiles.length].focus();
    };
  };
  return whenSized(box, paint);
}
