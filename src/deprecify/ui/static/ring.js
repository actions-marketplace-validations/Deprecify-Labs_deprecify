// Rings around your app: the groups, the packages you chose, and what those bring in. A bigger
// slice is used by more of your files. Slices too small to read are put together in one.

import { h, svg } from "./dom.js";
import { whenSized } from "./charts.js";

const TURN = Math.PI * 2, LEAST = 11, LETTERS = 13;
const RINGS = { groups: [0.27, 0.46, 0.99], 1: [0.34, 0.99], 2: [0.27, 0.72, 0.99], 3: [0.26, 0.42, 0.8, 0.99] };
const pen = document.createElement("canvas").getContext("2d");

const wide = (text) => pen.measureText(text).width;
function cut(text, room) {
  if (wide(text) <= room) return text;
  if (text[0] === "@" && text.includes("/")) return cut(text.split("/")[1], room); // "@radix-ui/react-tabs": the end says more
  let end = text.length;
  while (end > 3 && wide(`${text.slice(0, end)}…`) > room) end -= 1;
  return end > 3 ? `${text.slice(0, end)}…` : "";
}

// Every slice, ring by ring: { node, from, to, ring }. A node is { key, label, weight, colour, kids() }.
function slices(root, radii, size) {
  const found = [];
  const lay = (node, from, to, ring) => {
    if (ring >= radii.length) return;
    const middle = ((radii[ring - 1] + radii[ring]) / 2) * size, kids = node.kids().sort((a, b) => b.weight - a.weight);
    const all = kids.reduce((sum, kid) => sum + kid.weight, 0), room = (to - from) * middle;
    let shown = kids.findIndex((kid) => (kid.weight / all) * room < LEAST);
    if (shown < 0 || shown === kids.length - 1) shown = kids.length;
    const rest = kids.slice(shown);
    const list = rest.length ? [...kids.slice(0, shown), node.more(rest)] : kids;
    let at = from;
    for (const kid of list) {
      const end = at + (kid.weight / all) * (to - from);
      found.push({ node: kid, from: at, to: end, ring });
      lay(kid, at, end, ring + 1);
      at = end;
    }
  };
  lay(root, 0, TURN, 1);
  return found;
}

function shape(from, to, inner, outer) {
  const end = Math.min(to, from + TURN - 0.0001), large = end - from > Math.PI ? 1 : 0;
  const at = (r, a) => `${(r * Math.sin(a)).toFixed(2)} ${(-r * Math.cos(a)).toFixed(2)}`;
  return `M${at(outer, from)}A${outer} ${outer} 0 ${large} 1 ${at(outer, end)}L${at(inner, end)}A${inner} ${inner} 0 ${large} 0 ${at(inner, from)}Z`;
}

// The name along the slice when it's wide enough, or across it when it's tall enough.
function label({ node, from, to }, inner, outer) {
  const angle = (from + to) / 2, r = (inner + outer) / 2, along = (to - from) * r, degrees = (angle * 180) / Math.PI;
  const spare = outer - inner - LETTERS * 1.25; // straight words on a round slice need some height to spare
  const bent = spare > 0 && along > 34 ? cut(node.label, Math.min(along * 0.84, Math.sqrt(8 * inner * spare))) : "";
  const across = along > LETTERS * 1.02 ? cut(node.label, outer - inner - 10) : "";
  const flat = bent.length >= across.length;
  const text = flat ? bent : across;
  if (!text) return null;
  const left = degrees > 180, low = degrees > 90 && degrees < 270;
  const turn = flat ? degrees + (low ? 180 : 0) : degrees + (left ? 90 : -90);
  const x = r * Math.sin(angle), y = -r * Math.cos(angle);
  return svg("text", { transform: `translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${turn.toFixed(1)})`, dy: "0.35em", "text-anchor": "middle" }, text);
}

// root: the middle. depth: how many rings. choose(node): a slice was clicked. up: go back out.
export function ringChart(root, { depth, choose, up, chosen, name }) {
  const box = h("div.rings"), tip = h("div.tip", { hidden: true });
  const paint = (width) => {
    const size = Math.min(width, 640) / 2, radii = RINGS[depth];
    pen.font = `${LETTERS}px ${getComputedStyle(box).fontFamily}`;
    const parts = slices(root, radii, size).map((slice, i) => {
      const { node, from, to, ring } = slice, inner = radii[ring - 1] * size + 1.5, outer = radii[ring] * size;
      return svg("g.slice", {
        role: "button", tabindex: i ? "-1" : "0", "aria-label": `${node.label}. ${node.about}`, "data-key": `slice:${node.key}`,
        "aria-pressed": String(node.key === chosen), onclick: () => choose(node), onfocus: () => tell(node), onblur: () => { tip.hidden = true; },
        onpointermove: (event) => tell(node, event), onpointerleave: () => { tip.hidden = true; },
      }, svg("path", { d: shape(from, to, inner, outer), style: node.colour ? { fill: `color-mix(in srgb, ${node.colour} ${node.pale ? 16 : 40}%, var(--card))` } : {} }),
      label(slice, inner, outer));
    });
    const tell = (node, event) => {
      tip.replaceChildren(h("b", node.label), h("span", node.about));
      tip.hidden = false;
      const at = box.getBoundingClientRect(), x = event ? event.clientX - at.left : width / 2, y = event ? event.clientY - at.top : 0;
      tip.style.left = `${Math.max(0, Math.min(width - tip.offsetWidth, x + 14))}px`;
      tip.style.top = `${Math.min(size * 2 - tip.offsetHeight, y + 16)}px`;
    };
    const middle = svg("g", { class: up ? "middle back" : "middle", ...(up ? { role: "button", tabindex: "0", "aria-label": "Back out", "data-key": "slice:out", onclick: up } : {}) },
      svg("circle", { r: radii[0] * size - 3 }),
      svg("text.strong", { "text-anchor": "middle", dy: root.about ? "-0.2em" : "0.35em" }, cut(root.label, radii[0] * size * 1.7)),
      root.about ? svg("text.quiet", { "text-anchor": "middle", dy: "1.15em" }, cut(up ? "Go back" : root.about, radii[0] * size * 1.75)) : null);
    const keys = (event) => {
      const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
      if (event.key === "Escape" && up) return up();
      const now = event.target.closest(".slice, .back");
      if ((event.key === "Enter" || event.key === " ") && now) return event.preventDefault(), now.dispatchEvent(new MouseEvent("click"));
      if (step && parts.length) event.preventDefault(), parts[(parts.indexOf(now) + step + parts.length) % parts.length].focus();
    };
    box.replaceChildren(svg("svg", { width: size * 2, height: size * 2, viewBox: `${-size} ${-size} ${size * 2} ${size * 2}`, role: "group", "aria-label": name, onkeydown: keys }, parts, middle), tip);
  };
  return whenSized(box, paint);
}

// A thin ring of a few counts: [[colour, how many], ...], with a number in the middle.
export function countRing(parts, title, text) {
  const all = parts.reduce((sum, [, n]) => sum + n, 0) || 1, gap = parts.filter(([, n]) => n).length > 1 ? 0.06 : 0;
  let at = 0;
  const arcs = parts.filter(([, n]) => n).map(([colour, n]) => {
    const from = at, to = at += Math.max((n / all) * TURN, 0.09);
    return [colour, from, to];
  });
  const over = at / TURN; // tiny counts are drawn a little bigger, so that they can be seen
  return svg("svg", { width: 132, height: 132, viewBox: "-66 -66 132 132", role: "img", "aria-label": `${title} ${text}` },
    arcs.map(([colour, from, to]) => svg("path", { d: shape(from / over + gap / 2, to / over - gap / 2, 53, 64), style: { fill: colour } })),
    svg("text.big", { "text-anchor": "middle", dy: "0.1em" }, title), svg("text.quiet", { "text-anchor": "middle", dy: "1.6em" }, text));
}
