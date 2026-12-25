// Every page, in the order of the menu. `when` says whether this report has anything for it, so a
// report made before a check existed doesn't show an empty page.

import { overview } from "./pages/overview.js";
import { problemsPage } from "./pages/problems.js";
import { mapPage } from "./pages/map.js";
import { fixPage } from "./pages/fix.js";
import { planPage } from "./pages/plan.js";
import { historyPage } from "./pages/history.js";
import { packagesPage } from "./pages/packages.js";
import { licencesPage } from "./pages/licences.js";
import { settingsPage } from "./pages/settings.js";
import { live, store } from "./store.js";

export const PAGES = {
  overview: { title: "Overview", draw: overview },
  problems: { title: "Problems", draw: problemsPage },
  fix: { title: "Fix it", under: "problems", draw: fixPage, hidden: true },
  map: { title: "Code map", draw: mapPage, when: () => store.report?.map },
  packages: { title: "Packages", draw: packagesPage },
  licences: { title: "Licences", draw: licencesPage, when: () => store.report?.licences },
  plan: { title: "Fix plan", draw: planPage },
  history: { title: "History", draw: historyPage },
  settings: { title: "Settings", draw: settingsPage, last: true, when: () => live },
};

export const available = () => Object.entries(PAGES).filter(([, page]) => !page.when || page.when());
