// docs/GUIDE.md as a page. Its text is only in the finished HTML, not in the page's script:
// in the browser, `html` is empty, and what is in the document already stays.

import { html, sections } from 'virtual:guide';
import { useState } from 'react';
import { REPO } from '../config.ts';
import { Title } from '../parts/bits.tsx';

const here = typeof document === 'undefined' ? null : document;
const TEXT = here ? here.getElementById('guide')?.innerHTML ?? '' : html;
const SECTIONS: [string, string][] = here
  ? [...here.querySelectorAll<HTMLAnchorElement>('.side a')].map((link) => [link.hash.slice(1), link.textContent ?? ''])
  : sections;

export function Guide() {
  const [body] = useState({ __html: TEXT });
  return (
    <>
      <Title about={<>Every command, option and check, with real output. This is <a href={`${REPO}/blob/main/docs/GUIDE.md`}>GUIDE.md</a>, from the repository.</>}>The whole guide</Title>
      <div className="pad"><div className="wide doc">
        <nav className="side" aria-label="On this page"><div>{SECTIONS.map(([id, title]) => <a key={id} href={`#${id}`}>{title}</a>)}</div></nav>
        <div className="article guide" id="guide" dangerouslySetInnerHTML={body} suppressHydrationWarning />
      </div></div>
    </>
  );
}
