"""JavaScript and TypeScript projects: install with npm, Yarn or pnpm (from the lockfile),
then run Jest, Vitest, Mocha or `node --test` with their own results and coverage output."""

from __future__ import annotations

from pathlib import Path

from deprecify.scanner.javascript.grammar import EXTENSIONS
from deprecify.verify.node_version import package, version
from deprecify.verify.reports import istanbul, jest, junit, lcov
from deprecify.verify.runner import OUT, Run

INSTALLS = (
    ("pnpm-lock.yaml", "corepack pnpm install --frozen-lockfile"),
    ("yarn.lock", "YARN_NODE_LINKER=node-modules corepack yarn install --frozen-lockfile"),
    ("package-lock.json", "npm ci --no-audit --no-fund"),
    ("npm-shrinkwrap.json", "npm ci --no-audit --no-fund"),
)
COVERAGE = f"{OUT}/coverage/coverage-final.json"
TESTS = {
    "jest": f"npx --no-install jest --ci --json --outputFile={OUT}/jest.json --coverage "
            f"--coverageReporters=json --coverageDirectory={OUT}/coverage",
    "vitest": f"npx --no-install vitest run --reporter=default --reporter=junit "
              f"--outputFile.junit={OUT}/junit.xml",
    "mocha": f"npx --no-install mocha --reporter xunit --reporter-option output={OUT}/junit.xml",
    "node": f"node --test --test-reporter=junit --test-reporter-destination={OUT}/junit.xml "
            f"--experimental-test-coverage --test-reporter=lcov "
            f"--test-reporter-destination={OUT}/lcov.info",
}  # fmt: skip


class NodeTools:
    kind, files = "node", tuple(sorted(EXTENSIONS))
    manifests = ("package.json", *(lock for lock, _ in INSTALLS))

    def __init__(self, runner: str, install: str, node: int, deps: set[str]) -> None:
        self.runner, self.install, self.deps = runner, install, deps
        self.image = f"node:{node}-bookworm-slim"

    def setup(self) -> str:
        return f"export COREPACK_ENABLE_DOWNLOAD_PROMPT=0 && {self.install}"

    def prepare(self, tree: Path) -> None:
        pass

    def test(self) -> str:
        command = TESTS[self.runner]
        if self.runner == "vitest" and "@vitest/coverage-v8" in self.deps:
            command += " --coverage.enabled --coverage.reporter=json"
            command += f" --coverage.reportsDirectory={OUT}/coverage"
        if self.runner == "mocha" and "c8" in self.deps:
            command = f"npx --no-install c8 --reporter=json --report-dir={OUT}/coverage {command}"
        return command

    def read(self, tree: Path) -> Run | None:
        if self.runner == "jest":
            found = jest(tree / OUT / "jest.json", tree)
        else:
            found = junit([tree / OUT / "junit.xml"])
        if found is None:
            return None
        if self.runner == "node":
            ran, code = lcov(tree / OUT / "lcov.info", tree)
        else:
            ran, code = istanbul(tree / COVERAGE, tree)
        return Run(found, ran, measured=code)


def plan(root: Path) -> NodeTools | None:
    """How to test a JavaScript project, or None when it has no test runner this knows."""
    data = package(root)
    deps = {*data.get("dependencies", {}), *data.get("devDependencies", {})}
    script = str(data.get("scripts", {}).get("test", ""))
    runner = next((r for r in ("vitest", "jest", "mocha") if r in deps or r in script), None)
    runner = runner or ("node" if "node --test" in script else None)
    if runner is None:
        return None
    install = next(
        (c for lock, c in INSTALLS if (root / lock).is_file()), "npm install --no-audit --no-fund"
    )
    node = max(version(root), 22) if runner == "node" else version(root)  # junit: 22+
    return NodeTools(runner, install, node, deps)
