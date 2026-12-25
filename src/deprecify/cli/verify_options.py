"""The options `deprecify migrate --verify` takes, and setting up its sandbox."""

from __future__ import annotations

from enum import StrEnum

import typer

from deprecify.cli.common import fail
from deprecify.verify import Docker, Local
from deprecify.verify.cache import folder


class Where(StrEnum):
    docker = "docker"
    local = "local"


Verify = typer.Option(
    "--verify",
    help="Run the project's tests before and after, in a container with no network, and "
    "label each change. With --apply, changes that break a test aren't written.",
)
Sandbox = typer.Option(
    "--sandbox",
    help="Where --verify runs the tests: docker (default), or local, on this machine with "
    "network access and no container.",
)
Timeout = typer.Option("--timeout", help="Seconds each install and test run may take.")
Mock = typer.Option(
    "--mock",
    help="Answer one API's requests from its OpenAPI spec during --verify, such as "
    "openai=openapi.yaml (openai or anthropic). Repeatable.",
)


def mock_specs(values: list[str] | None) -> dict[str, dict]:
    """--mock openai=spec.yaml -> {"openai": the spec's document}."""
    from deprecify.openapi import SpecError, load_spec
    from deprecify.verify.mocks import ENV

    found = {}
    for value in values or ():
        provider, _, spec = value.partition("=")
        if provider not in ENV or not spec:
            fail(f"--mock takes PROVIDER=SPEC, with PROVIDER one of {', '.join(ENV)}")
        try:
            found[provider] = load_spec(spec)
        except SpecError as exc:
            fail(str(exc))
    return found


def sandbox(where: Where):
    if where == Where.local:
        return Local(folder())
    if not Docker.available():
        fail("--verify runs the tests in Docker, which isn't running here. Start Docker, "
             "or pass --sandbox local to run them on this machine (no container).")  # fmt: skip
    return Docker(folder())
