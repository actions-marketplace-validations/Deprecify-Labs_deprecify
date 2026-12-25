# The website: deprecify.pages.dev

Plain pages, made from React when the site is built: `npm run build` writes one HTML file for each
address, so every page can be read without JavaScript. No cookies, no tracking, and nothing is
loaded from another site.

```bash
npm ci
npm run dev      # http://127.0.0.1:3000
npm test         # dates, sorting, the guide and its pictures
npm run lint     # types
npm run build    # writes dist/, and fails on a link that leads nowhere
```

You need Node.js 22. Run the commands in `website/`.

## Where things are

| Place | What it is |
|---|---|
| `src/pages.ts` | Every page, with its title and description |
| `src/pages/`, `src/parts/` | The pages, and the pieces they share |
| `src/logic.ts` | Days left, what stops next, and how Explore filters and sorts. Tested in `logic.test.ts` |
| `src/config.ts` | Addresses and numbers. `tests/test_website_data.py` checks each number against the code |
| `src/site.css` | The look. Colours and fonts are the dashboard's: `src/deprecify/theme/theme.css` |
| `scripts/plugins.ts` | Reads `docs/GUIDE.md` and its pictures for the guide page, and copies the dashboard to `/dashboard` |
| `scripts/pages.mjs` | Writes the pages and `sitemap.xml`, and checks the links |
| `public/_headers` | The security rules that Cloudflare Pages sends: only this site's own files may load |

## What is made by a tool

| File | Made by | When |
|---|---|---|
| `src/content/deadlines.json` | `uv run python tools/website_data.py` | A shutdown is added or changed |
| `public/explore/`, `src/content/explore.json` | `uv run python tools/explore.py --latest` | Every Monday, in a pull request |
| `public/example.json` | `uv run python tools/example/make.py` (needs Docker) | Every Monday, in the same pull request |
| `public/shots/` | `uv run tools/dashboard_images.py` (needs Google Chrome) | The dashboard looks different. The README and the guide show these pictures too |
| `public/og.jpg` | `uv run python tools/brand_images.py` (needs Google Chrome) | The look changes |

The dashboard on `/try` and `/explore/…` is the real one from `src/deprecify/ui/static`, on a saved
report. A report on somebody's project never has secret keys, weaknesses in its own code, or a
verdict on its licences: `tests/test_explore_tool.py` checks the files that are here.

## Putting it online

Cloudflare Pages builds it from `main`: folder `website`, command `npm run build`, output `dist`,
Node.js 22. Pull requests get a preview.
