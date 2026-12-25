// What the website takes from the rest of the repository, so that nothing is written twice:
// the guide (docs/GUIDE.md), and the dashboard itself, which runs here on saved reports.

import { existsSync, readFileSync, readdirSync } from 'node:fs';
import path from 'node:path';
import { Marked, type Tokens } from 'marked';
import type { Plugin } from 'vite';
import { fill } from './fill.mjs';

const REPO = path.resolve(import.meta.dirname, '../..');
const PUBLIC = path.join(REPO, 'website/public');
const ON_GITHUB = 'https://github.com/Deprecify-Labs/deprecify/blob/main/';

/** A heading's address, made the way GitHub makes it: the guide's own links use those. */
export const anchor = (text: string) =>
  text.toLowerCase().replace(/[^\p{L}\p{N}\s_-]/gu, '').trim().replace(/\s/g, '-');

const escape = (text: string) =>
  text.replace(/[&<>"]/g, (sign) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[sign]!);

/** A link in docs/GUIDE.md as it has to be on the website. */
export function address(href: string): string {
  if (/^(https?:|#)/.test(href)) return href;
  return new URL(href, `${ON_GITHUB}docs/`).href;
}

/** One of the dashboard's pictures, as Shot draws it. A WebP file says its size at byte 26, and
 *  ours are twice as big as they are shown. */
export function picture(href: string, alt: string): string {
  const file = path.join(REPO, 'docs', href), name = path.relative(PUBLIC, file), phone = name.replace('.webp', '-phone.webp');
  const size = readFileSync(file).subarray(26, 30), [width, height] = [size.readUInt16LE(0) / 2, size.readUInt16LE(2) / 2];
  const small = existsSync(path.join(PUBLIC, phone)) ? `<source media="(max-width: 640px)" srcset="/${phone}" width="390" height="640">` : '';
  return `<picture class="shot">${small}<img src="/${name}" alt="${escape(alt)}" width="${width}" height="${height}" loading="lazy" decoding="async"></picture>`;
}

export function guideHtml(markdown: string): { html: string; sections: [string, string][] } {
  const sections: [string, string][] = [];
  const marked = new Marked({
    renderer: {
      heading({ tokens, depth, text }: Tokens.Heading) {
        const plain = text.replace(/`/g, ''), id = anchor(plain);
        if (depth === 1) return '';
        if (depth === 2) sections.push([id, plain.split(/: | \(/)[0]]);
        return `<h${depth} id="${id}">${this.parser.parseInline(tokens)}</h${depth}>\n`;
      },
      link({ href, tokens }: Tokens.Link) {
        return `<a href="${escape(address(href))}">${this.parser.parseInline(tokens)}</a>`;
      },
      image({ href, text }: Tokens.Image) {
        return picture(href, text);
      },
      code({ text }: Tokens.Code) {
        return `<pre tabindex="0"><code>${escape(text)}</code></pre>\n`;
      },
    },
  });
  const html = marked.parse(markdown, { async: false })
    .replace(/<table>/g, '<div class="scroll" tabindex="0"><table>').replace(/<\/table>/g, '</table></div>');
  return { html, sections };
}

/** `import { html, sections } from 'virtual:guide'`: docs/GUIDE.md, for the server's side only. */
export function guide(): Plugin {
  const file = path.join(REPO, 'docs/GUIDE.md');
  return {
    name: 'guide',
    resolveId: (id) => (id === 'virtual:guide' ? '\0guide' : null),
    load(id, options) {
      if (id !== '\0guide') return null;
      this.addWatchFile(file);
      // In the browser the page is there already: main.tsx reads it back from the document.
      const { html, sections } = options?.ssr ? guideHtml(readFileSync(file, 'utf8')) : { html: '', sections: [] };
      return `export const html = ${JSON.stringify(html)};\nexport const sections = ${JSON.stringify(sections)};`;
    },
  };
}

/** The dashboard's own files, as `deprecify ui` serves them: path under /dashboard/ -> file. */
export function dashboardFiles(): Record<string, string> {
  const page = path.join(REPO, 'src/deprecify/ui/static'), theme = path.join(REPO, 'src/deprecify/theme');
  const files: Record<string, string> = { 'index.html': path.join(page, 'index.html'), 'assets/theme.css': path.join(theme, 'theme.css') };
  const add = (folder: string, under: string, ending: RegExp) => {
    for (const name of readdirSync(folder)) if (ending.test(name)) files[`assets/${under}${name}`] = path.join(folder, name);
  };
  add(page, '', /\.(js|css|svg)$/);
  add(path.join(page, 'pages'), 'pages/', /\.js$/);
  add(path.join(theme, 'fonts'), 'fonts/', /\.woff2$/);
  return files;
}

/** Its page asks for one script, which asks for more: naming all of them saves the waiting. */
function dashboardPage(files: Record<string, string>): string {
  const scripts = Object.keys(files).filter((name) => name.endsWith('.js'));
  const early = scripts.map((name) => `<link rel="modulepreload" href="${name}">`).join('\n');
  return readFileSync(files['index.html'], 'utf8').replace('</head>', `${early}\n</head>`);
}

const TYPES: Record<string, string> = {
  html: 'text/html', js: 'text/javascript', css: 'text/css', svg: 'image/svg+xml', woff2: 'font/woff2',
};

export function dashboard(): Plugin {
  const files = dashboardFiles();
  const body = (name: string) => (name === 'index.html' ? dashboardPage(files) : readFileSync(files[name]));
  return {
    name: 'dashboard',
    configureServer(server) {
      server.middlewares.use('/dashboard/', (request, response, next) => {
        const name = new URL(request.url ?? '/', 'http://here').pathname.slice(1) || 'index.html';
        if (!files[name]) return next();
        response.setHeader('Content-Type', TYPES[name.split('.').at(-1)!]);
        response.end(body(name));
      });
    },
    generateBundle() {
      if (this.environment.config.consumer === 'server') return;
      for (const name of Object.keys(files)) this.emitFile({ type: 'asset', fileName: `dashboard/${name}`, source: body(name) });
    },
  };
}

/** `npm run dev` draws each page on the server too, as the build does. */
export function pages(): Plugin {
  return {
    name: 'pages',
    configureServer(server) {
      return () => {
        server.middlewares.use(async (request, response, next) => {
          try {
            const url = new URL(request.originalUrl ?? '/', 'http://here').pathname;
            const site = await server.ssrLoadModule('/src/render.tsx');
            const html = fill(readFileSync('index.html', 'utf8'), site, url, new Date().toISOString().slice(0, 10));
            response.setHeader('Content-Type', 'text/html');
            response.end(await server.transformIndexHtml(url, html));
          } catch (error) {
            next(error);
          }
        });
      };
    },
  };
}
