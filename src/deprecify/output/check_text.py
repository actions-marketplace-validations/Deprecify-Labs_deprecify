"""`deprecify check` as plain text, grouped by how soon each change breaks."""

from __future__ import annotations

from deprecify.deprecations import BUCKETS, CheckReport, bucket
from deprecify.deprecations.freshness import released, stale_note
from deprecify.output.labels import ICON, deadline, files_line, pinned_lines, plural, unread


def summary(report: CheckReport) -> str:
    counts = dict.fromkeys(BUCKETS, 0)
    for finding in report.findings:
        counts[bucket(finding.deprecation, report.as_of)] += 1
    parts = [f"{count} {name}" for name, count in counts.items() if count]
    if not report.findings:
        return "No known deprecations affect this code."
    verb = "affects" if len(report.findings) == 1 else "affect"
    return f"{plural(len(report.findings), 'deprecation')} {verb} this code: {', '.join(parts)}."


def render(report: CheckReport, show_sites: int = 5) -> str:
    scan = report.scan
    data = f" (data from {when:%d %b %Y})" if (when := released()) else ""
    lines = [
        f"Checked {files_line(scan.files_scanned, scan.languages)} in {scan.root}",
        f"against {plural(report.checked, 'deprecation')}{data}, as of {report.as_of:%d %b %Y}.",
    ]
    if note := stale_note():
        lines += ["", note]
    for name in BUCKETS:
        group = [f for f in report.findings if bucket(f.deprecation, report.as_of) == name]
        if not group:
            continue
        lines += ["", f"{name.upper()} ({len(group)})"]
        for finding in group:
            entry = finding.deprecation
            lines.append(f"  {ICON[name]} {entry.title}")
            lines.append(f"    {entry.provider} · {deadline(entry, report.as_of)}")
            lines += [f"    {line}" for line in pinned_lines(finding)]
            if entry.replacement:
                lines.append(f"    Replace with: {entry.replacement}")
            lines.append(f"    Source: {entry.source}")
            for site in finding.sites[:show_sites]:
                lines.append(f"      {site.file}:{site.line}  {site.symbol}")
            hidden = len(finding.sites) - show_sites
            if hidden > 0:
                lines.append(f"      … and {hidden} more (use --all to show)")
    lines += ["", summary(report)]
    if missed := unread(report.scan.errors):
        lines += ["", *missed]
    return "\n".join(lines) + "\n"
