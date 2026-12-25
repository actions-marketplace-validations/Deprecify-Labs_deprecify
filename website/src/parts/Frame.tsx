// The menu above every page, and the links below it.

import { useState } from 'react';
import { CHANGELOG, LICENCE, REPO } from '../config.ts';

const MENU = [['/try', 'Try it'], ['/explore', 'Explore'], ['/docs', 'Docs'], ['/providers', 'Providers'], ['/security', 'Security']];

const Logo = () => <a className="logo" href="/"><img src="/favicon.svg" alt="" width="28" height="28" />Deprecify</a>;

export function Header({ at }: { at: string }) {
  const [open, setOpen] = useState(false);
  return (
    <header className="top-bar" onKeyDown={(event) => event.key === 'Escape' && setOpen(false)}>
      <div>
        <Logo />
        <nav id="menu" className={open ? 'open' : undefined} aria-label="Main">
          {MENU.map(([to, name]) => <a key={to} href={to} aria-current={at === to || at.startsWith(`${to}/`) ? 'page' : undefined}>{name}</a>)}
        </nav>
        <a className="button white small" href={REPO}>GitHub</a>
        <button type="button" className="button small menu" aria-expanded={open} aria-controls="menu" onClick={() => setOpen(!open)}>Menu</button>
      </div>
    </header>
  );
}

export function Footer() {
  return (
    <footer>
      <div className="wide">
        <Logo />
        {MENU.slice(1, 3).map(([to, name]) => <a key={to} href={to}>{name}</a>)}
        <a href="/providers">For API providers</a>
        <a href="/security">Security</a>
        <a href={CHANGELOG}>What’s new</a>
        <a href={LICENCE}>Apache 2.0 licence</a>
        <a href={REPO}>GitHub</a>
      </div>
    </footer>
  );
}
