// Small pieces that several pages use.

import { useEffect, useState, type ReactNode } from 'react';

/** Today, as 2026-12-25. It is the day the page was made until the browser takes over. */
export function useToday(built: string): string {
  const [today, setToday] = useState(built);
  useEffect(() => {
    const now = new Date();
    setToday(new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10));
  }, []);
  return today;
}

export function CopyButton({ text, className, label = 'Copy' }: { text: string; className?: string; label?: string }) {
  const [said, setSaid] = useState('');
  async function copy() {
    const done = await navigator.clipboard?.writeText(text).then(() => true, () => false);
    setSaid(done ? 'Copied' : 'Press ⌘C');
    setTimeout(() => setSaid(''), 2000);
  }
  return <button type="button" className={className} onClick={copy} aria-label={said ? undefined : `${label}: ${text}`}><span role="status">{said || label}</span></button>;
}

/** A command to copy. */
export const Command = ({ children }: { children: string }) => (
  <div className="command"><code tabIndex={0}>{children}</code><CopyButton text={children} /></div>
);

/** A picture of the dashboard: one for a wide screen, and one for a phone. */
export function Shot({ name, alt, width, height, first = false }: { name: string; alt: string; width: number; height: number; first?: boolean }) {
  return (
    <picture className="shot">
      <source media="(max-width: 640px)" srcSet={`/shots/${name}-phone.webp`} width={390} height={640} />
      <img src={`/shots/${name}.webp`} alt={alt} width={width} height={height} loading={first ? 'eager' : 'lazy'} fetchPriority={first ? 'high' : undefined} decoding="async" />
    </picture>
  );
}

/** The dark band at the top of every page but the first. */
export const Title = ({ children, about }: { children: ReactNode; about: ReactNode }) => (
  <section className="title"><div className="wide"><h1>{children}</h1><p>{about}</p></div></section>
);

export const Table = ({ head, rows }: { head?: string[]; rows: ReactNode[][] }) => (
  <div className="scroll" tabIndex={0}>
    <table>
      {head && <thead><tr>{head.map((name) => <th key={name} scope="col">{name}</th>)}</tr></thead>}
      <tbody>{rows.map((row, i) => <tr key={i}>{row.map((cell, j) => <td key={j}>{cell}</td>)}</tr>)}</tbody>
    </table>
  </div>
);

export const Columns = ({ items, count }: { items: [string, ReactNode][]; count: 3 | 4 }) => (
  <div className={`columns of-${count}`}>{items.map(([title, text]) => <div key={title}><h3>{title}</h3><p>{text}</p></div>)}</div>
);
