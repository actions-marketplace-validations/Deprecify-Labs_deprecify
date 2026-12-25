// The drawings. Each one redraws itself when its box changes size, until the page changes.

import { day, h, svg } from "./dom.js";

const watchers = new Set();
export function stopDrawing() {
  for (const watcher of watchers) watcher.disconnect();
  watchers.clear();
}

// Call paint(width) now that the box is on the page, and again whenever its width changes.
export function whenSized(box, paint) {
  let last = 0;
  const watcher = new ResizeObserver(([entry]) => {
    const width = Math.round(entry.contentRect.width);
    if (width && width !== last) paint(last = width);
  });
  watchers.add(watcher);
  watcher.observe(box);
  return box;
}

const DAY = 86400000;
const time = (iso) => Date.parse(`${iso}T00:00:00Z`);
const iso = (ms) => new Date(ms).toISOString().slice(0, 10);

// The score over the last `range` days, as steps: it holds until the next scan. `read` is where
// the day under the pointer is told, and `events` says in words what moved it.
export function scoreLine(days, range, height, read, events = () => "") {
  const box = h("div.chart"), end = time(days.at(-1).date), first = time(days[0].date);
  const from = Math.max(end - range * DAY, Math.min(first, end - 14 * DAY));
  const at = (ms) => days.findLast((d) => time(d.date) <= ms) || null;
  const rest = matchMedia("(hover: none)").matches ? "Touch the line to read a day" : "Move over the line to read a day";
  read.textContent = days.length > 1 ? rest : "It starts today";
  return whenSized(box, (width) => {
    const left = 30, right = width - 8, low = height - 26, shown = days.filter((d) => time(d.date) >= from);
    const scores = [at(from) || days[0], ...shown].map((d) => d.score);
    const top = Math.min(100, Math.ceil((Math.max(...scores) + 5) / 10) * 10);
    const bottom = Math.max(0, Math.min(Math.floor((Math.min(...scores) - 5) / 10) * 10, top - 30));
    const x = (ms) => left + ((ms - from) / (end - from || 1)) * (right - left);
    const y = (score) => low - ((score - bottom) / (top - bottom)) * (low - 12);
    const begin = Math.max(from, first), start = at(begin) || days[0];
    let path = `M${x(begin)} ${y(start.score)}`;
    for (const d of shown) path += `H${x(time(d.date))}V${y(d.score)}`;
    const marks = [bottom, (top + bottom) / 2, top].map((v) => [
      svg("line", { x1: left, x2: right, y1: y(v), y2: y(v), stroke: "var(--line)" }),
      svg("text.quiet", { x: 0, y: y(v) + 4 }, Math.round(v))]);
    const moves = shown.filter((d, i) => (i ? shown[i - 1] : at(time(d.date) - DAY))?.score !== d.score || d === days.at(-1));
    const cursor = svg("g", { visibility: "hidden" },
      svg("line", { y1: 8, y2: low, stroke: "var(--muted)", "stroke-dasharray": "3 3" }), svg("circle", { r: 4.5, fill: "var(--ink)" }));
    let now = end;
    const tell = (ms) => {
      now = Math.max(begin, Math.min(end, ms));
      const d = at(now), when = iso(now);
      cursor.setAttribute("visibility", "visible");
      for (const name of ["x1", "x2"]) cursor.firstChild.setAttribute(name, x(now));
      cursor.lastChild.setAttribute("cx", x(now));
      cursor.lastChild.setAttribute("cy", y(d.score));
      const why = d.date === when ? events(d) : "";
      read.textContent = `${now === end ? "Latest" : day(when, false)}: ${d.score}${why ? `. ${why}` : ""}`;
    };
    const chart = svg("svg", {
      width, height, tabindex: "0", role: "img",
      "aria-label": `Score from ${start.score} to ${days.at(-1).score}. Use the arrow keys to read each day.`,
      onpointermove: (event) => tell(from + Math.round((((event.offsetX - left) / (right - left)) * (end - from)) / DAY) * DAY),
      onpointerleave: () => { cursor.setAttribute("visibility", "hidden"); read.textContent = rest; },
      onkeydown: (event) => {
        const step = { ArrowLeft: -DAY, ArrowRight: DAY }[event.key];
        if (step) tell(now + step), event.preventDefault();
      },
    }, marks, svg("path", { d: `${path}V${low}H${x(begin)}Z`, fill: "var(--brand)", opacity: 0.1 }),
    svg("path", { d: path, fill: "none", stroke: "var(--brand)", "stroke-width": 1.8 }),
    moves.map((d) => svg("circle", { cx: x(time(d.date)), cy: y(d.score), r: 3.6, fill: "var(--brand)", stroke: "var(--card)", "stroke-width": 1.5 })),
    svg("text.quiet", { x: left, y: height - 4 }, day(iso(from), false)),
    svg("text.quiet", { x: right, y: height - 4, "text-anchor": "end" }, day(iso(end), false)), cursor);
    box.replaceChildren(chart);
  });
}
