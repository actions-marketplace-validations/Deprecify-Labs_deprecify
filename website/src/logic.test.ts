import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { address, anchor, guideHtml, picture } from '../scripts/plugins.ts';
import { daysTo, find, headline, left, upcoming, what, type Deadline, type Project } from './logic.ts';

const read = (name: string) => JSON.parse(readFileSync(new URL(name, import.meta.url), 'utf8'));
const deadlines: Deadline[] = read('./content/deadlines.json');
const projects: Project[] = read('./content/explore.json');

test('days are whole, also over a change of the clocks', () => {
  assert.equal(daysTo('2027-01-14', '2026-12-25'), 20);
  assert.equal(daysTo('2027-04-01', '2027-03-01'), 31);
  assert.deepEqual(['2027-01-13', '2027-01-14', '2027-01-15'].map((day) => left('2027-01-14', day)), ['1 day', 'Today', 'Off']);
});

test('the countdown moves on once its day has passed', () => {
  assert.match(headline(deadlines, '2026-12-25')!.title, /^GPT-4o stops/);
  const after = headline(deadlines, '2027-01-15')!;
  assert.ok(after.date >= '2027-01-15');
  assert.equal(headline(deadlines, '2999-01-01'), null);
  assert.ok(upcoming(deadlines, '2027-01-15', 7).every(({ date }) => date >= '2027-01-15'));
});

test('a title is cut to what stops', () => {
  assert.equal(what('gpt-image-2 shuts down on the OpenAI API'), 'gpt-image-2');
  assert.equal(what('Claude Opus 4.5 retires on the Claude API'), 'Claude Opus 4.5');
  assert.ok(upcoming(deadlines, '2026-12-25', 9).every(({ title }) => what(title).length > 2));
});

test('projects are found, filtered and sorted', () => {
  assert.equal(projects.length, 12);
  const names = (...ask: [string, string, 'next' | 'score' | 'most' | 'name']) => find(projects, ...ask).map(({ repo }) => repo);
  assert.deepEqual(names('simonw', '', 'name'), ['simonw/llm']);
  assert.ok(names('', 'Java', 'name').every((repo) => repo.startsWith('langchain4j/')));
  assert.ok(names('', 'Python', 'name').includes('mem0ai/mem0') && names('', 'TypeScript', 'name').includes('mem0ai/mem0'));
  const scores = find(projects, '', '', 'score').map(({ score }) => score);
  assert.deepEqual(scores, [...scores].sort((a, b) => b - a));
});

test('the guide becomes a page with GitHub’s own addresses', () => {
  assert.equal(anchor('`deprecify scan`: which APIs your code uses'.replace(/`/g, '')), 'deprecify-scan-which-apis-your-code-uses');
  assert.equal(address('../README.md'), 'https://github.com/Deprecify-Labs/deprecify/blob/main/README.md');
  assert.equal(address('#security-problems'), '#security-problems');
  const { html, sections } = guideHtml(readFileSync(new URL('../../docs/GUIDE.md', import.meta.url), 'utf8'));
  assert.ok(sections.length > 10 && !/<h1/.test(html));
  for (const [, id] of html.matchAll(/href="#([^"]+)"/g)) assert.ok(html.includes(`id="${id}"`), id);
  assert.ok(!html.includes('href="../') && !html.includes('src="../') && !/<script/i.test(html));
});

test('the guide’s pictures are the website’s own, at their right size', () => {
  const wide = picture('../website/public/shots/overview.webp', 'The "Overview"');
  assert.match(wide, /<source [^>]*srcset="\/shots\/overview-phone\.webp"/);
  assert.match(wide, /<img src="\/shots\/overview\.webp" alt="The &quot;Overview&quot;" width="1280" height="760"/);
  assert.ok(!picture('../website/public/shots/night.webp', '').includes('<source'));
});
