// Every page there is, with what a search engine and a shared link say about it.

import projects from './content/explore.json';
import { plural } from './logic.ts';

interface Page { path: string; title: string; about: string }

export const PAGES: Page[] = [
  {
    path: '/', title: 'Deprecify: know what will break your app, and fix it first',
    about: 'Checks your code for API shutdowns, unsafe packages, licence conflicts and risky lines, on your own computer, and shows you every fix before anything changes. Free and open source.',
  },
  {
    path: '/try', title: 'Try the dashboard · Deprecify',
    about: 'The whole Deprecify dashboard on an example project. Click anything, also Fix it. Nothing to install.',
  },
  {
    path: '/explore', title: `${projects.length} open-source projects, checked every week · Deprecify`,
    about: 'What popular open-source AI projects still use that has stopped working, or soon will.',
  },
  ...projects.map((one) => ({
    path: `/explore/${one.slug}`, title: `${one.repo} · Deprecify`,
    about: `${plural(one.problems, 'problem')} found in ${one.repo}, ${one.own} of them in its own code. ${one.about}.`,
  })),
  {
    path: '/docs', title: 'Docs · Deprecify',
    about: 'Install Deprecify, open the dashboard and fix the first problem. Then the terminal, GitHub Actions and AI assistants.',
  },
  {
    path: '/docs/guide', title: 'The whole guide · Deprecify',
    about: 'Every command, option and check of Deprecify, with real output.',
  },
  {
    path: '/providers', title: 'For API providers · Deprecify',
    about: 'Retiring an API? Ship the fix with the notice: a migration kit finds your customers’ old calls and changes them.',
  },
  {
    path: '/security', title: 'Security · Deprecify',
    about: 'What Deprecify reads, what it runs and where, and everything that uses the internet.',
  },
  { path: '/404', title: 'Page not found · Deprecify', about: 'There is no page at this address.' },
];

export const pageAt = (path: string): Page => PAGES.find((page) => page.path === path) ?? PAGES.at(-1)!;
