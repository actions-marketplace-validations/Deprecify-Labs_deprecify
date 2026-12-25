"""The registry's building blocks: ecosystems, API providers and their SDK packages."""

from __future__ import annotations

from dataclasses import dataclass

PYPI = "pypi"
NPM = "npm"
MAVEN = "maven"
ECOSYSTEMS = (PYPI, NPM, MAVEN)

# Categories, in the order the README and `deprecify apis` list them.
AI_MODELS = "AI models"
AI_MEDIA = "AI speech, images and embeddings"
AI_TOOLS = "AI frameworks and vector databases"
PAYMENTS = "Payments and commerce"
MESSAGING = "Messaging and email"
DEVTOOLS = "Developer platforms"
BUSINESS = "CRM, productivity and documents"
WEB = "Identity, analytics, maps and social"
CLOUD = "Cloud"
CATEGORIES = (AI_MODELS, AI_MEDIA, AI_TOOLS, PAYMENTS, MESSAGING, DEVTOOLS, BUSINESS, WEB, CLOUD)


@dataclass(frozen=True)
class Provider:
    """An API provider: its name, where its API lives and where it announces changes."""

    name: str  # registry key, e.g. "openai"
    title: str  # display name, e.g. "OpenAI"
    category: str
    base_urls: tuple[str, ...] = ()  # API hosts, so raw HTTP calls are found in any language
    changelog: str = ""  # the page where it announces deprecations and breaking changes


@dataclass(frozen=True)
class KnownApi:
    """One SDK package of a provider, in one ecosystem."""

    provider: str
    package: str  # PyPI name, npm name or Maven "groupId:artifactId"; may end in "*"
    import_name: str  # Python module, npm import path or Java package
    ecosystem: str = PYPI
    aliases: tuple[str, ...] = ()  # older or alternative package names for the same SDK


def provider(name: str, title: str, category: str, urls: str = "", changelog: str = "") -> Provider:
    """A provider; `urls` is a space-separated list of API base URLs."""
    return Provider(name, title, category, tuple(urls.split()), changelog)


def py(provider: str, package: str, module: str, aliases: tuple[str, ...] = ()) -> KnownApi:
    """A PyPI package and the module code imports."""
    return KnownApi(provider, package, module, PYPI, aliases)


def npm(provider: str, package: str) -> KnownApi:
    """An npm package; its name is also the import path."""
    return KnownApi(provider, package, package, NPM)


def mvn(provider: str, coordinates: str, java_package: str) -> KnownApi:
    """A Maven artifact ("groupId:artifactId", used by Maven and Gradle) and its Java package."""
    return KnownApi(provider, coordinates, java_package, MAVEN)
