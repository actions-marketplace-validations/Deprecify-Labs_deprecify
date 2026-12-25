"""Layer 10: raw HTTP calls such as fetch(), axios and new URL()."""

from __future__ import annotations

from collections.abc import Iterator

from tree_sitter import Node

from deprecify.known_apis import NPM, api_for, match_url
from deprecify.scanner.javascript.constants import HTTP_FUNCTIONS, HTTP_VERBS, URL_KEYS
from deprecify.scanner.javascript.definitions import Definitions
from deprecify.scanner.javascript.syntax import named, node_text, property_name, string_value


def _options(arguments: list[Node]) -> Iterator[tuple[str | None, Node | None]]:
    """The keys and values of the objects a call is given: axios({ url, method })."""
    for pair in (p for argument in arguments if argument.type == "object" for p in named(argument)):
        if pair.type == "pair":
            key = pair.child_by_field_name("key")
            quoted = key is not None and key.type == "string"
            yield string_value(key) if quoted else node_text(key), pair.child_by_field_name("value")


class Http(Definitions):
    def _record_http(self, node: Node, function: Node | None, args: Node | None) -> None:
        """fetch("https://api.openai.com/v1/models"), axios.post(url), new URL(path, base)."""
        if function is None:
            return
        name = property_name(function) if function.type != "identifier" else node_text(function)
        if name not in HTTP_FUNCTIONS:
            return
        arguments = named(args)
        method = name.upper() if name in HTTP_VERBS else ("GET" if name == "fetch" else "HTTP")
        urls = arguments[:1]
        for key, value in _options(arguments):
            if key in URL_KEYS and value is not None:
                urls.append(value)
            elif key == "method":
                method = (self._static_string(value) or method).upper()
        found = self._based(arguments) if name == "URL" else None
        found = found or next(filter(None, map(self._known, urls)), None)
        if found:
            provider, url = found
            self._add(api_for(provider, NPM), node, f"{method} {url}", "http")

    def _based(self, arguments: list[Node]) -> tuple[str, str] | None:
        """new URL("/v1/models", BASE): the provider and the whole address."""
        if len(arguments) < 2:
            return None
        path, base = (self._static_string(argument) for argument in arguments[:2])
        if not base or path is None or path.startswith(("http:", "https:")):
            return None
        provider = match_url(base)
        return (provider, f"{base.rstrip('/')}/{path.lstrip('/')}") if provider else None

    def _known(self, expression: Node) -> tuple[str, str] | None:
        url = self._static_string(expression)
        provider = match_url(url) if url else None
        return (provider, url.split("?")[0]) if provider else None
