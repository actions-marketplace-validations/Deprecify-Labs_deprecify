"""What the knowledge base holds, and what `deprecify check` reports."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from deprecify.models import CallSite, ScanReport

# What kind of change an entry describes.
KINDS = {
    "shutdown": "stops working",  # a model, endpoint or API version is switched off
    "removal": "was removed",  # an SDK release removed or renamed it
    "end-of-support": "loses support",  # the SDK gets no more fixes, security ones included
    "deprecation": "is deprecated",  # announced, with no removal date yet
}


@dataclass(frozen=True)
class Deprecation:
    """One entry in the knowledge base. Every entry cites the page it comes from."""

    id: str
    provider: str
    title: str
    kind: str  # a key of KINDS
    source: str  # the provider's own page that announces it
    replacement: str = ""
    announced: date | None = None
    sunset: date | None = None  # when it stops working, was removed or loses support
    notes: str = ""
    symbols: dict[str, tuple[str, ...]] = field(default_factory=dict)  # ecosystem|"http"
    models: tuple[str, ...] = ()  # model IDs, found as string literals in code
    sdks: tuple[str, ...] = ()  # ecosystems where every use of the provider's SDK counts
    removed_in: dict[str, str] = field(default_factory=dict)  # ecosystem -> SDK version
    versions: dict[str, str] = field(default_factory=dict)  # ecosystem -> ">=1.0, <2"
    examples: dict[str, str] = field(default_factory=dict)  # code that must be found
    safe: dict[str, str] = field(default_factory=dict)  # code that must not be found
    # The model IDs are also used by other hosts: count them only in files using the provider.
    shared_ids: bool = False
    # Retired model ID -> the one the provider names in `replacement`, where it names exactly one.
    replacements: dict[str, str] = field(default_factory=dict)
    # Retired model ID -> the ones it names, where it names several for the same kind of request.
    options: dict[str, tuple[str, ...]] = field(default_factory=dict)


@dataclass
class KnowledgeBase:
    entries: list[Deprecation]

    @property
    def replacements(self) -> dict[str, str]:
        """Retired model ID -> the next model its provider names."""
        return {old: new for entry in self.entries for old, new in entry.replacements.items()}

    def final(self, model: str) -> str | None:
        """The model to move to, following replacements that are retired too."""
        mapping, seen = self.replacements, set()
        while model in mapping and model not in seen:
            seen.add(model)
            model = mapping[model]
        return model if seen and model not in self.models else None

    def choices(self, model: str) -> list[str]:
        """The models in use that a provider names instead: a person picks one of them."""
        retired, named = self.models, {k: (v,) for k, v in self.replacements.items()}
        named |= {old: new for entry in self.entries for old, new in entry.options.items()}
        line = [model]
        for name in line:  # one that is retired too leads on to what replaces it
            line += [new for new in named.get(name, ()) if new not in line]
        return [name for name in line if name not in retired]

    @property
    def models(self) -> dict[str, list[Deprecation]]:
        """Model ID -> the entries that retire it."""
        found: dict[str, list[Deprecation]] = {}
        for entry in self.entries:
            for model in entry.models:
                found.setdefault(model, []).append(entry)
        return found


@dataclass
class Finding:
    """A deprecation that affects the scanned code, and every place it does."""

    deprecation: Deprecation
    sites: list[CallSite] = field(default_factory=list)
    ecosystems: set[str] = field(default_factory=set)
    pinned: dict[str, tuple[str, str, str]] = field(
        default_factory=dict
    )  # (package, version, file)


@dataclass
class CheckReport:
    scan: ScanReport
    as_of: date
    checked: int  # knowledge-base entries checked
    findings: list[Finding] = field(default_factory=list)
