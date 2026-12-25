// After saving: how to open the pull request. A person does that, never Deprecify.

import { copyButton, h, link } from "../dom.js";
import { store } from "../store.js";
import { card } from "../parts.js";

export function openPullRequest(fix) {
  const { url } = store.report.repo, { branch } = fix.saved, push = `git push -u origin ${branch}`;
  const step = (title, text, value) => h("li", h("div", h("b", title), text), copyButton(value));
  const page = url.startsWith("https://github.com/") ? `${url}/compare/${branch}?expand=1` : "";
  return card("Open the pull request", h("span.muted", "Saved on ", h("span.mono", branch)), h("ol.steps",
    step("Send the branch to your Git host", h("code", push), push),
    step("Paste this title", h("p", fix.title, page ? [" ", link(page, "Open GitHub's page for it")] : null), fix.title),
    step("Paste this description", h("pre", fix.description), fix.description)));
}
