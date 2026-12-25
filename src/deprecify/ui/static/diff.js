// One changed file: green for a new line, red for one that's gone, and a gap where lines are left out.

import { h, plural } from "./dom.js";

function line([old, now, text]) {
  const kind = old === null ? "add" : now === null ? "del" : null;
  return h("span", { class: kind }, h("i", old ?? ""), h("i", now ?? ""), h("b", { "aria-label": { add: "New line", del: "Removed line" }[kind] }, { add: "+", del: "−" }[kind] || " "), text || " ");
}

export function diffCard(file, i, counts) {
  const body = file.blocks.map((block, n) => [
    n || block[0]?.[0] > 1 || block[0]?.[1] > 1 ? h("p.gap", "Lines not shown") : null,
    h("pre.code.diff", { tabindex: "0", "aria-label": `Changes in ${file.file}` }, block.map(line)),
  ]);
  return h("details.card.file", { id: `file-${i}`, open: !file.lock },
    h("summary.head", h("span.mono", file.file), h("span.space"), counts), body,
    file.more ? h("p.gap", `${plural(file.more, "more line")} not shown`) : null);
}
