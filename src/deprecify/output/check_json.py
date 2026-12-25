"""`deprecify check` as JSON, for scripts and dashboards."""

from __future__ import annotations

import json
from dataclasses import asdict

from deprecify.deprecations import BUCKETS, CheckReport, bucket, days_left
from deprecify.deprecations.freshness import released
from deprecify.deprecations.versions import status


def to_dict(report: CheckReport) -> dict:
    findings = []
    for finding in report.findings:
        entry = finding.deprecation
        findings.append(
            {
                "id": entry.id,
                "provider": entry.provider,
                "title": entry.title,
                "kind": entry.kind,
                "announced": entry.announced.isoformat() if entry.announced else None,
                "sunset": entry.sunset.isoformat() if entry.sunset else None,
                "days_left": days_left(entry, report.as_of),
                "bucket": bucket(entry, report.as_of),
                "replacement": entry.replacement,
                "source": entry.source,
                "notes": entry.notes,
                "ecosystems": sorted(finding.ecosystems),
                "removed_in": entry.removed_in,
                "pinned": {
                    eco: {
                        "package": package,
                        "version": version,
                        "source": source,
                        "status": status(entry.removed_in[eco], version)
                        if eco in entry.removed_in
                        else None,
                    }
                    for eco, (package, version, source) in sorted(finding.pinned.items())
                },
                "sites": [asdict(site) for site in finding.sites],
            }
        )
    counts = dict.fromkeys(BUCKETS, 0)
    for item in findings:
        counts[item["bucket"]] += 1
    return {
        "root": report.scan.root,
        "as_of": report.as_of.isoformat(),
        "files_scanned": report.scan.files_scanned,
        "languages": report.scan.languages,
        "deprecations_checked": report.checked,
        "data_from": when.isoformat() if (when := released()) else None,
        "summary": counts,
        "findings": findings,
        "errors": report.scan.errors,
    }


def render(report: CheckReport) -> str:
    return json.dumps(to_dict(report), indent=2) + "\n"
