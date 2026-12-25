// The last step of the build: every page as a finished HTML file, the site map, and a look at
// every link between them. A page that names a file that isn't there stops the build.

import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { fill } from './fill.mjs';

const dist = path.resolve('dist');
const site = await import(pathToFileURL(path.join(dist, '.render/render.js')).href);
const built = new Date().toISOString().slice(0, 10);
const fonts = readdirSync(path.join(dist, 'assets')).filter((name) => /^funnel-.*\.woff2$/.test(name));
const early = fonts.map((name) => `<link rel="preload" as="font" type="font/woff2" crossorigin href="/assets/${name}" />`).join('\n    ');
const template = readFileSync(path.join(dist, 'index.html'), 'utf8').replace('<!--head-->', `<!--head-->\n    ${early}`);

const fileOf = (url) => path.join(dist, url === '/' ? 'index.html' : `${url}.html`);
const made = new Map();
for (const { path: url } of site.PAGES) {
  const file = fileOf(url), html = fill(template, site, url, built);
  mkdirSync(path.dirname(file), { recursive: true });
  writeFileSync(file, html);
  made.set(url, html);
}

const missing = [];
for (const [url, html] of made) {
  for (const [, named] of html.matchAll(/(?:href|src|srcSet)="(\/[^"#?]*|#[^"]+)/gi)) {
    if (named.startsWith('#')) {
      if (!html.includes(`id="${named.slice(1)}"`)) missing.push(`${url}: ${named}`);
    } else if (!made.has(named) && !existsSync(path.join(dist, named, named.endsWith('/') ? 'index.html' : ''))) {
      missing.push(`${url}: ${named}`);
    }
  }
}
if (missing.length) {
  console.error(`These links go nowhere:\n  ${[...new Set(missing)].join('\n  ')}`);
  process.exit(1);
}

const listed = site.PAGES.filter(({ path: url }) => url !== '/404').map(({ path: url }) => `  <url><loc>${site.SITE}${url}</loc><lastmod>${built}</lastmod></url>`);
writeFileSync(path.join(dist, 'sitemap.xml'), `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${listed.join('\n')}\n</urlset>\n`);
rmSync(path.join(dist, '.render'), { recursive: true });
console.log(`${made.size} pages, every link between them works`);
