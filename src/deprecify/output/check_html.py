"""`deprecify check` as one self-contained HTML page."""

from __future__ import annotations

from deprecify.deprecations import BUCKETS, CheckReport, bucket
from deprecify.output.check_text import summary
from deprecify.output.html import CLASS, esc, link, page, sites_table
from deprecify.output.labels import deadline, files_line, pinned_lines, plural, unread


def _tiles(report: CheckReport) -> str:
    counts = dict.fromkeys(BUCKETS, 0)
    for finding in report.findings:
        counts[bucket(finding.deprecation, report.as_of)] += 1
    tiles = "".join(
        f"<div class='tile {CLASS[name]}'><b>{count}</b><span>{esc(name)}</span></div>"
        for name, count in counts.items()
    )
    return f"<section class='tiles' aria-label='Summary'>{tiles}</section>"


def _finding(report: CheckReport, finding) -> str:
    entry = finding.deprecation
    name = bucket(entry, report.as_of)
    parts = []
    if entry.replacement:
        parts.append(f"<p><b>Replace with:</b> {esc(entry.replacement)}</p>")
    parts.append(f"<p><b>Source:</b> {link(entry.source, entry.source)}</p>")
    parts += [f"<p>{esc(line)}</p>" for line in pinned_lines(finding)]
    if entry.notes:
        parts.append(f"<p>{esc(entry.notes)}</p>")
    rows = [(f"{s.file}:{s.line}", s.symbol, s.kind) for s in finding.sites]
    parts.append(sites_table(rows))
    is_open = " open" if name in ("overdue", "within 30 days") else ""
    return (
        f"<details{is_open}><summary>"
        f"<span class='badge {CLASS[name]}'>{esc(name)}</span>"
        f"<span class='title'>{esc(entry.title)}</span>"
        f"<div class='meta'>{esc(entry.provider)} · {esc(deadline(entry, report.as_of))} · "
        f"{plural(len(finding.sites), 'place')}</div>"
        f"</summary><div class='body'>{''.join(parts)}</div></details>"
    )


def render(report: CheckReport) -> str:
    scan = report.scan
    subtitle = (
        f"{scan.root} · {files_line(scan.files_scanned, scan.languages)} · "
        f"{plural(report.checked, 'deprecation')} checked · as of {report.as_of:%d %b %Y}"
    )
    body = _tiles(report) + f"<h2>{esc(summary(report))}</h2>"
    if missed := unread(report.scan.errors):
        items = "".join(f"<li>{esc(line.strip())}</li>" for line in missed[1:])
        body += f"<p><b>{esc(missed[0])}</b></p><ul>{items}</ul>"
    if not report.findings:
        body += "<p class='empty'>Nothing in the knowledge base affects this code.</p>"
    body += "".join(_finding(report, finding) for finding in report.findings)
    return page("Deprecify check", subtitle, body)
