import { renderToString } from 'react-dom/server';
import { App } from './App.tsx';

export { SITE } from './config.ts';
export { PAGES, pageAt } from './pages.ts';
export const render = (path: string, built: string) => renderToString(<App path={path} built={built} />);
