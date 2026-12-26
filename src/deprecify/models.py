"""Shared data types. The CLI, the GitHub Action and any hosted service all use these."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from deprecify.yourcode.keys import mask


@dataclass(frozen=True)
class Dependency:
    """A package listed in a manifest (requirements.txt, package.json, pom.xml...) or a lockfile."""

    name: str
    specifier: str  # e.g. ">=1.0" as written, or "==1.54.0" from a lockfile
    source: str  # manifest path, relative to the scanned root
    locked: bool = False  # True when it comes from a lockfile (the version actually installed)
    ecosystem: str = "pypi"  # "pypi", "npm" or "maven"


@dataclass(frozen=True)
class CallSite:
    """One place in the code that uses a known API."""

    file: str  # relative to the scanned root
    line: int
    # e.g. "openai.OpenAI().chat.completions.create" or "POST https://api.stripe.com/v1/charges"
    symbol: str
    # "import", "call", "reference" (an attribute or exception) or "http" (a raw HTTP call)
    kind: str = "call"

    def __post_init__(self) -> None:
        """An address can hold a key, as in api.telegram.org/bot<key>/getMe. Every report is made
        from call sites, so it's hidden here."""
        object.__setattr__(self, "symbol", mask(self.symbol))


@dataclass
class ApiUsage:
    """Everything the scan found for one API provider in one ecosystem."""

    provider: str  # e.g. "openai"
    package: str  # the package that provides the SDK, e.g. "openai" or "com.stripe:stripe-java"
    ecosystem: str = "pypi"  # "pypi" (Python), "npm" (JavaScript/TypeScript) or "maven" (Java)
    declared: Dependency | None = None  # what a manifest asks for
    locked: Dependency | None = None  # what a lockfile pins
    call_sites: list[CallSite] = field(default_factory=list)


@dataclass
class ScanReport:
    root: str
    files_scanned: int
    languages: dict[str, int] = field(default_factory=dict)  # files scanned per language
    apis: list[ApiUsage] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)
