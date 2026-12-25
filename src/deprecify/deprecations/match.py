"""Match what a scan found against the knowledge base."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from pathlib import Path

from deprecify.deprecations.deadlines import BUCKETS, bucket
from deprecify.deprecations.hits import hits, manifest_site
from deprecify.deprecations.literals import prefix_allowed
from deprecify.deprecations.model import Deprecation, Finding, KnowledgeBase
from deprecify.deprecations.versions import pinned, satisfies
from deprecify.known_apis import MAVEN, NPM, PROVIDER_INFO, PYPI
from deprecify.known_apis.model import AI_MEDIA, AI_MODELS, AI_TOOLS
from deprecify.models import ApiUsage, CallSite, ScanReport

ECOSYSTEM_OF = {
    "Python": PYPI,
    "JavaScript": NPM,
    "TypeScript": NPM,
    "Java": MAVEN,
    "Config": "config",
}
_AI = {AI_MODELS, AI_MEDIA, AI_TOOLS}


class _Found:
    """The findings so far, one for each entry."""

    def __init__(self) -> None:
        self.by_id: dict[str, Finding] = {}

    def add(self, entry: Deprecation, ecosystem: str, sites: list[CallSite], pin=None) -> None:
        finding = self.by_id.setdefault(entry.id, Finding(entry))
        finding.ecosystems.add(ecosystem)
        finding.sites.extend(sites)
        if pin is not None:
            finding.pinned[ecosystem] = pin

    def in_order(self, as_of: date) -> list[Finding]:
        """Most urgent first, with each place in the code once."""
        for finding in self.by_id.values():
            unique = {(s.file, s.line, s.symbol): s for s in finding.sites}
            finding.sites = [unique[place] for place in sorted(unique)]
        return sorted(
            self.by_id.values(),
            key=lambda f: (
                BUCKETS.index(bucket(f.deprecation, as_of)),
                f.deprecation.sunset or date.max,
                f.deprecation.id,
            ),
        )


def find(
    report: ScanReport,
    knowledge_base: KnowledgeBase,
    literals: list[tuple[str, str, CallSite]],
    as_of: date,
) -> list[Finding]:
    """Findings, most urgent first. Model IDs count only in repositories that use AI APIs."""
    found = _Found()
    by_provider: dict[str, list[Deprecation]] = defaultdict(list)
    for entry in knowledge_base.entries:
        by_provider[entry.provider].append(entry)
    for usage in report.apis:
        pin = pinned(usage)
        for entry in by_provider.get(usage.provider, ()):
            sites = _places(entry, usage, pin, Path(report.root))
            if sites is not None:
                found.add(entry, usage.ecosystem, sites, pin)
    if any(PROVIDER_INFO[usage.provider].category in _AI for usage in report.apis):
        _find_models(report, knowledge_base, literals, found)
    return found.in_order(as_of)


def _places(entry: Deprecation, usage: ApiUsage, pin, root: Path) -> list[CallSite] | None:
    """Where this use of an SDK is what the entry is about. None when it isn't."""
    spec = entry.versions.get(usage.ecosystem)
    if spec and pin and not satisfies(pin[1], spec):
        return None  # the pinned version isn't one this entry is about
    if usage.ecosystem in entry.sdks:  # the whole SDK is affected
        return usage.call_sites or manifest_site(root, usage)
    return [s for s in usage.call_sites if hits(entry, usage.ecosystem, s)] or None


def _find_models(report: ScanReport, knowledge_base: KnowledgeBase, literals, found) -> None:
    """Model IDs in the text of the code and the settings files."""
    files: dict[str, set[str]] = defaultdict(set)  # provider -> files that use it
    for usage in report.apis:
        files[usage.provider].update(s.file for s in usage.call_sites)
    for language, prefix, site in literals:
        for entry in knowledge_base.models.get(site.symbol, ()):
            another = entry.shared_ids and site.file not in files.get(entry.provider, ())
            if prefix_allowed(entry.provider, prefix) and not another:
                found.add(entry, ECOSYSTEM_OF.get(language, PYPI), [site])
