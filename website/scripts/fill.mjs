// One finished page: index.html with the page's own title, words and share text in it.

const safe = (text) => text.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');

export function fill(template, site, path, built) {
  const page = site.pageAt(path), title = safe(page.title), about = safe(page.about);
  const head = [
    `<title>${title}</title>`,
    `<meta name="description" content="${about}" />`,
    page.path === '/404' ? '<meta name="robots" content="noindex" />' : `<link rel="canonical" href="${site.SITE}${page.path}" />`,
    `<meta property="og:title" content="${title}" />`,
    `<meta property="og:description" content="${about}" />`,
    `<meta property="og:url" content="${site.SITE}${page.path}" />`,
  ].join('\n    ');
  return template.replace('<!--built-->', built).replace('<!--head-->', () => head).replace('<!--page-->', () => site.render(page.path, built));
}
