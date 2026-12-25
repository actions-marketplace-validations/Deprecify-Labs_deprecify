import type { ReactElement } from 'react';
import projects from './content/explore.json';
import type { Project } from './logic.ts';
import { pageAt } from './pages.ts';
import { Docs } from './pages/Docs.tsx';
import { Explore } from './pages/Explore.tsx';
import { Guide } from './pages/Guide.tsx';
import { Home } from './pages/Home.tsx';
import { NotFound } from './pages/NotFound.tsx';
import { Providers } from './pages/Providers.tsx';
import { Report, Try } from './pages/Report.tsx';
import { Security } from './pages/Security.tsx';
import { Footer, Header } from './parts/Frame.tsx';

const PLAIN: Record<string, (props: { built: string }) => ReactElement> = {
  '/': Home, '/explore': Explore, '/docs': Docs, '/docs/guide': Guide, '/providers': Providers, '/security': Security, '/404': NotFound,
};

/** `built` is the day this page was made: dates count from it until the browser says today's. */
export function App({ path, built }: { path: string; built: string }) {
  const page = pageAt(path);
  const project = (projects as Project[]).find(({ slug }) => page.path === `/explore/${slug}`);
  const Body = PLAIN[page.path];
  const whole = !Body; // the dashboard fills the rest of the window
  return (
    <div className={whole ? 'whole' : undefined}>
      <a className="skip" href="#main">Skip to the content</a>
      <Header at={page.path} />
      <main id="main">{project ? <Report project={project} /> : Body ? <Body built={built} /> : <Try />}</main>
      {!whole && <Footer />}
    </div>
  );
}
