"""`deprecify scan` as plain text."""

from __future__ import annotations

from deprecify.models import ScanReport
from deprecify.output.labels import LANGUAGE, files_line, plural, requirement


def render(report: ScanReport, show_sites: int = 5) -> str:
    lines = [f"Scanned {files_line(report.files_scanned, report.languages)} in {report.root}", ""]
    if not report.apis:
        lines.append("No known API SDKs found.")
    for usage in report.apis:
        declared = (
            f"{requirement(usage.declared)} ({usage.declared.source})"
            if usage.declared
            else "not declared in a manifest"
        )
        if usage.locked:
            version = usage.locked.specifier.removeprefix("==")
            declared += f", locked {version} ({usage.locked.source})"
        uses = sum(1 for site in usage.call_sites if site.kind != "import")
        name = f"{usage.provider} ({LANGUAGE.get(usage.ecosystem, usage.ecosystem)})"
        lines.append(f"● {name}  [{declared}]  {plural(uses, 'use')}")
        lines += (f"    {s.file}:{s.line}  {s.symbol}" for s in usage.call_sites[:show_sites])
        hidden = len(usage.call_sites) - show_sites
        if hidden > 0:
            lines.append(f"    … and {hidden} more (use --all to show)")
    return "\n".join(lines) + "\n"


def render_markdown(report: ScanReport) -> str:
    lines = [
        "## Deprecify scan",
        "",
        f"{files_line(report.files_scanned, report.languages)} · {plural(len(report.apis), 'API')}",
        "",
        "| API | Language | Declared | Locked | Uses |",
        "|---|---|---|---|---|",
    ]
    for usage in report.apis:
        declared = f"`{requirement(usage.declared)}`" if usage.declared else "—"
        locked = f"`{usage.locked.specifier.removeprefix('==')}`" if usage.locked else "—"
        uses = sum(1 for site in usage.call_sites if site.kind != "import")
        language = LANGUAGE.get(usage.ecosystem, usage.ecosystem)
        lines.append(f"| {usage.provider} | {language} | {declared} | {locked} | {uses} |")
    return "\n".join(lines) + "\n"
