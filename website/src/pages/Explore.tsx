import { useState } from 'react';
import { ISSUES } from '../config.ts';
import all from '../content/explore.json';
import { SEVERITIES, day, daysTo, find, mainLanguages, left, nameOf, type Order, type Project } from '../logic.ts';
import { Columns, Title, useToday } from '../parts/bits.tsx';

const projects = all as Project[];
const LANGUAGES = [...new Set(projects.flatMap(mainLanguages))].sort();
const ORDERS: [Order, string][] = [['next', 'Next deadline'], ['score', 'Highest score'], ['most', 'Most problems'], ['name', 'Name']];

/** How many problems of each seriousness, drawn as parts of one line. */
function Bar({ severities }: Pick<Project, 'severities'>) {
  const counts = SEVERITIES.map((name) => [name, severities[name] ?? 0] as const).filter(([, count]) => count);
  const total = counts.reduce((sum, [, count]) => sum + count, 0);
  let at = 0;
  return (
    <svg className="bar" role="img" aria-label={counts.map(([name, count]) => `${count} ${name}`).join(', ') || 'No problems'} viewBox="0 0 100 8" preserveAspectRatio="none">
      {counts.map(([name, count]) => {
        const from = at, width = (count / total) * 100;
        at += width;
        return <rect key={name} className={name} x={from} width={Math.max(0.6, width - 0.8)} height="8" />;
      })}
    </svg>
  );
}

function Card({ one, today }: { one: Project; today: string }) {
  const { next, since } = one, moved = since ? one.score - since.score : 0;
  return (
    <a className="card" href={`/explore/${one.slug}`}>
      <div className="head">
        <div><span>{one.repo.split('/')[0]}</span><h2>{nameOf(one)}</h2></div>
        <p className="score">{one.score}<small>of 100</small></p>
      </div>
      <p>{one.about}.{one.archived && ' Archived, so nobody updates it.'}</p>
      <Bar severities={one.severities} />
      <dl>
        <dt>Problems found</dt><dd>{one.problems}</dd>
        <dt>In its own code</dt><dd>{one.own}</dd>
        <dt>Next deadline</dt><dd>{next ? `${day(next)}, ${left(next, today).toLowerCase()}${daysTo(next, today) > 0 ? ' left' : ''}` : 'None'}</dd>
        {since && <><dt>Since {day(since.date)}</dt><dd>{since.new} new, {since.gone} gone{moved ? `, score ${moved > 0 ? '+' : '−'}${Math.abs(moved)}` : ''}</dd></>}
      </dl>
      <div className="foot"><span>{mainLanguages(one).join(', ')}</span><b>Open the report</b></div>
    </a>
  );
}

export function Explore({ built }: { built: string }) {
  const today = useToday(built);
  const [text, setText] = useState(''), [language, setLanguage] = useState(''), [order, setOrder] = useState<Order>('next');
  const shown = find(projects, text, language, order);
  return (
    <>
      <Title about="What each one still uses that has stopped working, or soon will. Tests and examples are counted apart from a project’s own code.">{projects.length} open-source projects, checked every week</Title>
      <div className="pad"><div className="wide">
        <div className="tools">
          <input type="search" placeholder="Find a project" aria-label="Find a project" value={text} onChange={(event) => setText(event.target.value)} />
          <div className="chips" role="group" aria-label="Language">
            {['', ...LANGUAGES].map((name) => <button key={name} type="button" aria-pressed={name === language} onClick={() => setLanguage(name)}>{name || 'All'}</button>)}
          </div>
          <label htmlFor="order">Sort by</label>
          <select id="order" value={order} onChange={(event) => setOrder(event.target.value as Order)}>
            {ORDERS.map(([value, name]) => <option key={value} value={value}>{name}</option>)}
          </select>
        </div>
        <p className="key">
          {SEVERITIES.map((name) => <span key={name}><i className={name} aria-hidden="true" />{name[0].toUpperCase() + name.slice(1)}</span>)}
          <span>The score is a measure of upkeep on one day, not a grade.</span>
        </p>
        <div className="cards">{shown.map((one) => <Card key={one.slug} one={one} today={today} />)}</div>
        <p role="status" className={shown.length ? 'hidden' : undefined}>{shown.length ? `${shown.length} projects` : 'No project matches.'}</p>
        <section className="made">
          <h2>How these are made</h2>
          <Columns count={3} items={[
            ['Anyone can repeat them', <>Each project is read at one exact commit with <code>deprecify audit</code>, the command you run at home. A person looks at every update before it goes live.</>],
            ['Fair to the projects', 'We never publish secret keys, or weaknesses in a project’s own code. Security problems shown here are public already. Licences are listed, never judged.'],
            ['A result isn’t always a bug', <>A tool may list old models on purpose. If something is wrong, or you want your project removed, <a href={ISSUES}>tell us on GitHub</a>.</>],
          ]} />
        </section>
      </div></div>
    </>
  );
}
