"""A self-contained HTML page in the dashboard's theme: styles and fonts inside it, no scripts,
nothing fetched from the web.

Every value that comes from the scanned code or the knowledge base goes through
`esc`, so a file name or symbol can't inject markup into the report.
"""

from __future__ import annotations

from html import escape
from importlib import resources
from string import Template

from deprecify import __version__, theme

CLASS = {
    "overdue": "overdue",
    "within 30 days": "d30",
    "within 90 days": "d90",
    "later": "later",
    "no date set": "nodate",
}


def esc(value: object) -> str:
    return escape(str(value), quote=True)


def link(url: str, text: str) -> str:
    """A link that opens without passing on where it came from. Only https links are made."""
    if not url.startswith("https://"):
        return esc(text)
    return f'<a href="{esc(url)}" rel="noopener noreferrer">{esc(text)}</a>'


def sites_table(rows: list[tuple[str, str, str]]) -> str:
    """Rows of (place, symbol, kind) as a table."""
    body = "".join(
        f"<tr><td class='mono'>{esc(place)}</td><td><code>{esc(symbol)}</code></td>"
        f"<td>{esc(kind)}</td></tr>"
        for place, symbol, kind in rows
    )
    return f"<table><tr><th>Where</th><th>What</th><th>Kind</th></tr>{body}</table>"


def page(title: str, subtitle: str, body: str) -> str:
    """Wrap `body` (already escaped HTML) in the page template."""
    template = Template(
        (resources.files("deprecify.output") / "templates" / "page.html").read_text(
            encoding="utf-8"
        )
    )
    return template.substitute(
        title=esc(title),
        subtitle=esc(subtitle),
        body=body,
        version=esc(__version__),
        theme=theme.inline(),
    )
