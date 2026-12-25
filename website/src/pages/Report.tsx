// The dashboard itself, on a saved report: the example project, or one of the public projects.

import { useEffect, useRef, type ReactNode } from 'react';
import { INSTALL, ISSUES, REPO } from '../config.ts';
import type { Project } from '../logic.ts';
import { CopyButton } from '../parts/bits.tsx';

/** What is open in the dashboard is in this page's address too, so a link leads back to it. */
function Dashboard({ report, title }: { report: string; title: string }) {
  const frame = useRef<HTMLIFrameElement>(null);
  useEffect(() => {
    const { current } = frame;
    if (!current) return;
    let inside: Window | null = null;
    const tell = () => inside && history.replaceState(null, '', location.pathname + inside.location.hash);
    const loaded = () => {
      inside = current.contentWindow;
      inside?.addEventListener('hashchange', tell);
    };
    current.addEventListener('load', loaded);
    current.src = `/dashboard/?report=${report}${location.hash}`;
    return () => current.removeEventListener('load', loaded);
  }, [report]);
  return <iframe ref={frame} title={title} />;
}

const Bar = ({ children }: { children: ReactNode }) => <div className="report-bar">{children}</div>;

export const Try = () => (
  <>
    <Bar>
      <h1>Example project</h1><span>The code is made up. The packages, their problems and the dates are real. Click anything, also Fix it.</span>
      <CopyButton className="button white small" text={INSTALL} label="Copy install command" />
    </Bar>
    <Dashboard report="/example.json" title="The dashboard, on an example project" />
  </>
);

export const Report = ({ project }: { project: Project }) => (
  <>
    <Bar>
      <a href="/explore">All projects</a><h1>{project.repo}</h1><span>{project.about}</span>
      <a className="roomy" href={`https://github.com/${project.repo}`}>Open on GitHub</a>
      <a className="roomy" href={`${ISSUES}?title=${encodeURIComponent(`Explore: a mistake in ${project.repo}`)}`}>Report a mistake</a>
    </Bar>
    <Dashboard report={`/explore/${project.slug}.json`} title={`The dashboard, on ${project.repo}`} />
    <noscript><p className="pad">The report needs JavaScript. The command <code>deprecify audit</code> gives the same list, on a copy of <a href={`${REPO}/blob/main/tools/explore.toml`}>the commit we read</a>.</p></noscript>
  </>
);
