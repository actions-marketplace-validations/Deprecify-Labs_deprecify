import { useState } from 'react';
import { CHANGELOG, LIMITATIONS, RESULTS, STATS, INSTALL } from '../config.ts';
import deadlines from '../content/deadlines.json';
import projects from '../content/explore.json';
import { day, daysTo, headline, left, nameOf, plural, upcoming, what, type Project } from '../logic.ts';
import { Columns, Command, Shot, Table, useToday } from '../parts/bits.tsx';

const Start = () => (
  <div className="start"><Command>{INSTALL}</Command><a className="button white" href="/try">Try the example</a></div>
);

function Hero() {
  return (
    <section className="hero">
      <div className="wide">
        <div className="top">
          <div>
            <a className="new" href={`${CHANGELOG}#200`}>Version 2: see what’s new</a>
            <h1>Know what will break your app, and fix it first.</h1>
          </div>
          <div>
            <p>Deprecify checks your code for API shutdowns, unsafe packages, licence conflicts and risky lines. It runs on your own computer, and shows you every fix before anything changes.</p>
            <Start />
            <p className="fine">Free and open source. For Python, JavaScript, TypeScript and Java. No account.</p>
          </div>
        </div>
        <div className="stage">
          <i className="sun" aria-hidden="true" />
          <a href="/try" aria-label="Open this example dashboard">
            <Shot name="overview" width={1280} height={760} first alt="The Deprecify dashboard: a health score out of 100, the score over 90 days, the most urgent problems, and problems by type" />
          </a>
        </div>
      </div>
    </section>
  );
}

const KINDS = [
  ['shutdown', 'API shutdowns', 'APIs and AI models that have stopped, or have a date when they will.'],
  ['security', 'Unsafe packages', 'Known security problems in what you install, updated every day.'],
  ['code', 'Risky code', 'Secret keys in files, database queries built from user text, and switched-off checks.'],
  ['outdated', 'Old packages', 'How far behind you are, and which lines an upgrade breaks.'],
  ['licence', 'Licence conflicts', 'Licences that ask for something you may not want to give.'],
  ['unused', 'Unused packages', 'Installed, but your code never uses them, so you can remove them.'],
] as const;

function Kinds() {
  const [kind, setKind] = useState<(typeof KINDS)[number]>(KINDS[0]);
  return (
    <section className="band">
      <div className="wide">
        <h2>Six kinds of problem, in one list</h2>
        <p className="lead">The most urgent is always at the top. Each one says what is wrong, which lines are affected, and what fixes it.</p>
        <div className="kinds">
          <div>
            {KINDS.map((one) => (
              <button key={one[0]} type="button" aria-pressed={one === kind} onClick={() => setKind(one)}><b>{one[1]}</b><span>{one[2]}</span></button>
            ))}
          </div>
          <Shot key={kind[0]} name={kind[0]} width={1180} height={760} alt={`The Problems page, open at ${kind[1].toLowerCase()}, with the details beside the list`} />
        </div>
      </div>
    </section>
  );
}

function FixIt() {
  return (
    <section className="band night">
      <div className="wide">
        <h2>Click Fix it, then read every line</h2>
        <p className="lead">Removed lines are red and added lines are green, in every file the fix touches. Nothing in your folder changes until you say so.</p>
        <Shot name="fix" width={1280} height={760} alt="The Fix it page: the changed files in red and green, with the example’s own tests passing before and after" />
        <Columns count={3} items={[
          ['Made on a copy', 'Your branch and your unsaved work stay as they are. The fix is saved to a new branch.'],
          ['Tested before and after', 'Your own tests run in Docker with no internet. With no tests, it says “not tested”, never “safe”.'],
          ['You open the pull request', 'Copy the title and description it wrote. Deprecify never merges, and never needs your GitHub account.'],
        ]} />
      </div>
    </section>
  );
}

function Dates({ built }: { built: string }) {
  const today = useToday(built), next = headline(deadlines, today);
  const days = next && daysTo(next.date, today);
  return (
    <section className="band apricot">
      <div className="wide dates">
        {next && <div>
          <h2>{next.title}</h2>
          <p className="huge">{days}<span>{days === 1 ? 'day' : 'days'} left</span></p>
          <p>{next.text}</p>
        </div>}
        <div>
          <h3>Next to stop</h3>
          <ul>
            {upcoming(deadlines, today, 7).map(({ date, title, api, source }) => (
              <li key={date + title}><b>{left(date, today)}</b><a href={source}>{what(title)}</a><span>{api}, {day(date)}</span></li>
            ))}
          </ul>
          <p>{STATS.deprecations} shutdowns and changes from {STATS.kbProviders} providers, each with a link to its announcement.</p>
        </div>
      </div>
    </section>
  );
}

const PARTS = [
  ['packages', 'Packages', 'Your app in the middle, the packages you chose, and what they bring in. Click one to see how old it is and where it’s used.', 'A ring chart of packages, coloured by health'],
  ['graph', 'Graph', 'What needs a package, and what it needs. The red ones have a known security problem.', 'The graph of one package: what needs it on the left, what it needs on the right'],
  ['licences', 'Licences', 'Say who uses your app. See what each licence lets you do, what it asks for, and which ones conflict. A guide, not legal advice.', 'Licences, with what each one allows and asks'],
  ['map', 'Code map', 'Every file at once. Bigger means more code, and the colour shows its worst problem.', 'The code map: every file as a box'],
  ['plan', 'Fix plan', 'What to do first, which fixes are ready, and your score after each step.', 'The fix plan: what to do first, with the score after each step'],
  ['history', 'History', 'What changed since the last scan, and why the score moved. New security problems become known every day.', 'The score over one year, and what changed it'],
] as const;

const BuiltOn = () => (
  <section className="band">
    <div className="wide">
      <h2>See what your app is built on</h2>
      <div className="two">
        {PARTS.map(([name, title, text, alt]) => <div key={name}><Shot name={name} width={960} height={640} alt={alt} /><h3>{title}</h3><p>{text}</p></div>)}
      </div>
    </div>
  </section>
);

const PLACES = [
  ['Your computer', 'The full dashboard, in your browser, answering only to your computer.', '$ deprecify ui'],
  ['Your terminal', 'The same results as text, JSON, HTML or SARIF, for any script or CI.', '$ deprecify audit\n$ deprecify check . \\\n    --fail-on overdue'],
  ['GitHub Actions', 'One comment on each pull request: what is new, and what is fixed.', '- uses: Deprecify-Labs/\n        deprecify@v2.0.0\n  with: {audit: true}'],
  ['Your AI assistant', 'It asks Deprecify before it writes a retired model or adds an unsafe package.', 'is_retired("gpt-4o")\n14 January 2027:\nuse gpt-6-luna'],
];

const Places = () => (
  <section className="band after">
    <div className="wide">
      <h2>Use it where you already work</h2>
      <div className="places">{PLACES.map(([title, text, code]) => <div key={title}><h3>{title}</h3><p>{text}</p><pre tabIndex={0}>{code}</pre></div>)}</div>
    </div>
  </section>
);

const Real = () => (
  <section className="band blue">
    <div className="wide real">
      <div>
        <h2>See it on {projects.length} real projects</h2>
        <p className="lead">Popular open-source AI projects, checked every week. Every result links to its line on GitHub.</p>
        <a className="button white" href="/explore">Explore the reports</a>
      </div>
      <div className="names">
        {(projects as Project[]).map((one) => <a key={one.slug} href={`/explore/${one.slug}`}><b>{nameOf(one)}</b><span>{plural(one.problems, 'problem')}</span></a>)}
      </div>
    </div>
  </section>
);

const Trust = () => (
  <section className="band">
    <div className="wide trust">
      <div>
        <h2>Your code never leaves your computer</h2>
        <p className="lead">There is no account and no tracking. This is what uses the internet:</p>
        <Table head={['What', 'What is sent']} rows={[
          ['Scan and check', 'Nothing. They work offline.'],
          ['Daily security list', 'Nothing about you. It’s a download, and the check runs on your computer.'],
          ['Newest versions and licences', 'Package names, to PyPI, npm or Maven Central. You can turn this off.'],
          ['AI fixes, only if you ask', 'The function being fixed, to Anthropic, with your own key.'],
        ]} />
        <p><a href="/security">Everything that uses the internet</a></p>
      </div>
      <div>
        <p className="percent">99.1%</p>
        <h3>of the API uses we checked by hand were right</h3>
        <p>337 of 340, on 57 open-source repositories. The checks that are new in version 2 were measured the same way, and each had to get at least 95 of 100 right.</p>
        <p><a href={RESULTS}>How we measured it</a></p>
      </div>
    </div>
  </section>
);

const Questions = () => (
  <section className="band after">
    <div className="questions">
      <h2>Questions</h2>
      <details open><summary>How is it different from Dependabot or Renovate?</summary><p>They raise version numbers. Deprecify also tells you which of your lines the new version breaks, and can change many of those lines too. You can use them together.</p></details>
      <details><summary>Will it change my code by itself?</summary><p>No. You see every changed line first. When you click save, it goes to a new branch, and you decide whether to merge it.</p></details>
      <details><summary>What does it cost?</summary><p>Nothing. It’s open source under the Apache 2.0 licence. The optional AI fixes use your own Anthropic key, and Anthropic bills you for those.</p></details>
      <details><summary>Can it miss things?</summary><p>Yes. When it doesn’t have enough information it says so, and it never calls your code safe. <a href={LIMITATIONS}>What it can’t do yet</a> is written down.</p></details>
    </div>
  </section>
);

const End = () => <section className="band end"><h2>Check your code before the next sunset</h2><Start /></section>;

export const Home = ({ built }: { built: string }) => (
  <><Hero /><Kinds /><FixIt /><Dates built={built} /><BuiltOn /><Places /><Real /><Trust /><Questions /><End /></>
);
