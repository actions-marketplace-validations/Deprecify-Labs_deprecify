import type { ReactNode } from 'react';
import { INSTALL, STATS } from '../config.ts';
import { Command, Shot, Table, Title } from '../parts/bits.tsx';

const Pre = ({ children }: { children: string }) => <pre tabIndex={0}>{children}</pre>;

const PARTS: [string, [id: string, title: string, body: ReactNode][]][] = [
  ['Start', [
    ['install', 'Install', <>
      <p>You need Python 3.12 or newer. The dashboard is included.</p>
      <Command>{INSTALL}</Command>
      <p>No pipx? <code>python3 -m pip install deprecify</code> works too, inside a virtual environment. <a href="/docs/guide#install">More ways to install it</a>.</p>
    </>],
    ['dashboard', 'The dashboard', <>
      <p>Open a terminal in your project and run this. It scans the folder and opens the dashboard in your browser. It answers only to your own computer.</p>
      <Command>deprecify ui</Command>
      <Shot name="overview" width={1280} height={760} alt="The dashboard’s Overview page" />
      <p><a href="/try">Try it here</a> on an example project, without installing anything.</p>
    </>],
    ['fix', 'Fix a problem', <>
      <p>Open a problem and click <b>Fix it</b>. Deprecify changes a copy of your code, runs your tests before and after in Docker, and shows every line. Click <b>Save to a new branch</b>, then copy the command, title and description to open the pull request yourself.</p>
      <p>Without Docker or tests, the fix says “not tested”. <a href="/docs/guide#fix-it">How it works</a>.</p>
    </>],
    ['ignore', 'Ignore a problem', <p>Give a reason and an end date. It’s saved in <code>deprecify.toml</code> in your repository, so your whole team sees the same list.</p>],
  ]],
  ['Use it', [
    ['terminal', 'Terminal', <>
      <p><code>audit</code> finds everything the dashboard finds. <code>check</code> looks only at API shutdowns, and works offline.</p>
      <Pre>{`deprecify audit                      # every kind of problem
deprecify audit -o report.html       # the dashboard as one file
deprecify audit --format sarif       # for code scanning
deprecify check . --fail-on overdue  # stop the build`}</Pre>
    </>],
    ['actions', 'GitHub Actions', <>
      <p>One comment on each pull request says what is new, what is fixed, and how the score moves. Old problems don’t stop anybody’s work: <code>fail-on</code> counts only what is new.</p>
      <Pre>{`- uses: actions/checkout@v7
- uses: Deprecify-Labs/deprecify@v2.0.0
  with: {audit: true, fail-on: high}`}</Pre>
      <p><a href="/docs/guide#pull-requests-from-ci-github-action">The whole workflow</a>, with a check every morning.</p>
    </>],
    ['assistants', 'AI assistants', <>
      <p>Claude Code, Codex, Cursor and Antigravity can ask Deprecify before they write code or add a package.</p>
      <Command>pipx install --force "deprecify[mcp]"</Command>
      <Command>deprecify assistants</Command>
    </>],
  ]],
  ['Look it up', [
    ['checks', 'What it checks', <Table rows={[
      ['API shutdowns', `${STATS.providers} APIs recognised, and ${STATS.deprecations} dated changes from ${STATS.kbProviders} providers`],
      ['Unsafe and harmful packages', 'Public security data for PyPI, npm and Maven, updated every day'],
      ['Old and unused packages', 'Your version, the newest one, and the lines an upgrade breaks'],
      ['Licences', 'What each one allows and asks for. A guide, not legal advice'],
      ['Your own code', 'Secret keys, unsafe database queries, switched-off checks, risky workflows'],
    ]} />],
    ['commands', 'All commands', <>
      <Table rows={[
        ['ui', 'Open the dashboard'], ['audit', 'Find every kind of problem'], ['scan', 'List the APIs your code uses'],
        ['check', 'Find API shutdowns'], ['migrate', 'Show or make the fixes'], ['notices', 'Write the licences file to ship with your app'],
        ['diff', 'Compare two versions of an API'], ['mcp', 'Answer your AI assistant'],
        ['assistants', 'Add Deprecify to your AI assistant'], ['key', 'Keep an Anthropic key for AI fixes'],
        ['apis', 'List the APIs it recognises'], ['deprecations', 'List the shutdowns it knows'],
        ['agent-check', 'Test whether AI agents can use your API'], ['kit', 'Make a migration kit for your customers'],
      ].map(([name, text]) => [<code>deprecify {name}</code>, text])} />
      <p>Every option, with real output, is in <a href="/docs/guide">the whole guide</a>.</p>
    </>],
  ]],
];

export const Docs = () => (
  <>
    <Title about="Install it, open the dashboard, fix the first problem. Everything else is here when you need it.">Docs</Title>
    <div className="pad"><div className="wide doc">
      <nav className="side" aria-label="On this page">
        {PARTS.map(([name, sections]) => <div key={name}><b>{name}</b>{sections.map(([id, title]) => <a key={id} href={`#${id}`}>{title}</a>)}</div>)}
        <div><b>More</b><a href="/docs/guide">The whole guide</a></div>
      </nav>
      <div className="article">{PARTS.flatMap(([, sections]) => sections).map(([id, title, body]) => <section key={id} id={id}><h2>{title}</h2>{body}</section>)}</div>
    </div></div>
  </>
);
