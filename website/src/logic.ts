// What the pages work out: dates, and which projects to show. No React and no browser in here.

export interface Deadline { date: string; api: string; title: string; source: string }

export interface Project {
  repo: string; slug: string; about: string; archived: boolean; scanned: string;
  languages: Partial<Record<string, number>>; score: number; problems: number; own: number;
  severities: Partial<Record<Severity, number>>; next: string | null;
  since: { date: string; score: number; new: number; gone: number } | null;
}
export const SEVERITIES = ['critical', 'high', 'medium', 'low'] as const;
type Severity = (typeof SEVERITIES)[number];

const DAY = 86_400_000;
/** Whole days from one date to another, as 2027-01-14. */
export const daysTo = (date: string, today: string) => Math.round((Date.parse(date) - Date.parse(today)) / DAY);

export const day = (date: string, year = false) =>
  new Date(date).toLocaleDateString('en-GB', { day: 'numeric', month: year ? 'long' : 'short', year: year ? 'numeric' : undefined, timeZone: 'UTC' });

export const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? '' : 's'}`;

export function left(date: string, today: string): string {
  const days = daysTo(date, today);
  return days < 0 ? 'Off' : days === 0 ? 'Today' : plural(days, 'day');
}

/** What stops, without where: "GPT-4o shuts down on the OpenAI API" is "GPT-4o". */
export const what = (title: string) =>
  title.replace(/\s+(shuts?|shutting) down.*$|\s+(retires?|stops?|is deprecated|are deprecated)\b.*$/i, '');

export const upcoming = (all: Deadline[], today: string, most: number) =>
  all.filter(({ date }) => date >= today).slice(0, most);

/** The one that the countdown on the first page is about: GPT-4o until it stops, then the next. */
export function headline(all: Deadline[], today: string): { title: string; text: string; date: string } | null {
  if (today <= '2027-01-14') {
    return {
      title: 'GPT-4o stops answering on 14 January', date: '2027-01-14',
      text: 'After that day, every call to it fails. Deprecify finds the lines, and OpenAI names gpt-6-luna as the replacement.',
    };
  }
  const [next] = upcoming(all, today, 1);
  return next ? { title: `${next.title}, ${day(next.date)}`, date: next.date, text: 'After that day, every call to it fails. Deprecify finds the lines.' } : null;
}

export const nameOf = (project: Project) => project.repo.split('/')[1];
const languagesOf = (project: Project) =>
  Object.entries(project.languages).sort((a, b) => b[1]! - a[1]!).map(([name]) => name);

/** The two that a card names, and that the filter looks at. */
export const mainLanguages = (project: Project) => languagesOf(project).slice(0, 2);

export type Order = 'next' | 'score' | 'most' | 'name';
const byName = (a: Project, b: Project) => nameOf(a).localeCompare(nameOf(b), 'en', { sensitivity: 'base' });
const ORDERS: Record<Order, (a: Project, b: Project) => number> = {
  next: (a, b) => (a.next ?? '9999').localeCompare(b.next ?? '9999') || byName(a, b),
  score: (a, b) => b.score - a.score || byName(a, b),
  most: (a, b) => b.problems - a.problems || byName(a, b),
  name: byName,
};

/** `language` is the one most of a project is written in; "" is any. */
export function find(all: Project[], text: string, language: string, order: Order): Project[] {
  const wanted = text.trim().toLowerCase();
  return all
    .filter((one) => (!language || mainLanguages(one).includes(language)) && `${one.repo} ${one.about}`.toLowerCase().includes(wanted))
    .sort(ORDERS[order]);
}
