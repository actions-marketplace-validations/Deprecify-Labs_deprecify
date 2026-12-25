"""Registry of the APIs Deprecify recognises.

Each API provider (`Provider`) has a display name, a category, the base URLs of
its API and the page where it announces deprecations. Each of its SDK packages
(`KnownApi`) ties the provider to one package in one ecosystem:

  * PyPI   (Python):                 package name and the module code imports
  * npm    (JavaScript/TypeScript):  package name, which is also the import path
  * Maven  (Java, via Maven or Gradle): "groupId:artifactId" and the Java package

A package name or npm import path ending in "*" is a prefix, for SDKs split into
many packages (`@aws-sdk/client-s3`, `software.amazon.awssdk:s3`, ...).

Providers live in one module per category (`ai_models`, `payments`, `cloud`...).
Adding an API is usually a two-line change there: open a pull request.
"""

from deprecify.known_apis.matching import (
    api_for,
    match_import,
    match_java,
    match_npm_import,
    match_url,
)
from deprecify.known_apis.model import (
    CATEGORIES,
    ECOSYSTEMS,
    MAVEN,
    NPM,
    PYPI,
    KnownApi,
    Provider,
)
from deprecify.known_apis.packages import match_package, normalise_package
from deprecify.known_apis.registry import BASE_URLS, KNOWN_APIS, PROVIDER_INFO, PROVIDERS

__all__ = [
    "BASE_URLS", "CATEGORIES", "ECOSYSTEMS", "KNOWN_APIS", "MAVEN", "NPM",
    "PROVIDERS", "PROVIDER_INFO", "PYPI", "KnownApi", "Provider", "api_for", "match_import",
    "match_java", "match_npm_import", "match_package", "match_url", "normalise_package",
]  # fmt: skip
