"""Python projects: a uv virtual environment, pytest under coverage.py with per-test contexts."""

from __future__ import annotations

import shlex
from pathlib import Path

from deprecify.verify.installed import LOCKED, keep_locked
from deprecify.verify.project import Plan
from deprecify.verify.results import executed, outcomes
from deprecify.verify.runner import OUT, Run

IMAGE = "ghcr.io/astral-sh/uv:0.11.26-python{python}-trixie-slim"  # uv as pinned in CI
COVERAGE = f"""[run]
data_file = {OUT}/data
relative_files = true
dynamic_context = test_function
source = .
omit = .venv/*, {OUT}/*
"""


class PythonTools:
    kind, runner, files = "python", "pytest", (".py",)
    manifests = (".txt", ".in", "pyproject.toml", "setup.cfg", "Pipfile", "uv.lock",
                 "poetry.lock", "Pipfile.lock", "pdm.lock")  # fmt: skip

    def __init__(self, plan: Plan) -> None:
        self.plan, self.image = plan, IMAGE.format(python=plan.python)
        self.locked = False  # known once there's a copy to look at

    def setup(self) -> str:
        install = " ".join(self.plan.install) + "".join(f" --group {g}" for g in self.plan.groups)
        venv = f"uv venv -q .venv --python {self.plan.python}"
        pip = f"uv pip install -q --python .venv/bin/python {install}"
        # With the versions of the lockfile, or without when they can't be installed here
        return f"{venv} && ({pip} -c {LOCKED} || {pip})" if self.locked else f"{venv} && {pip}"

    def prepare(self, tree: Path) -> None:
        self.locked = keep_locked(tree)
        (tree / OUT / "coveragerc").write_text(COVERAGE, encoding="utf-8")

    def test(self) -> str:
        rc = shlex.quote(f"{OUT}/coveragerc")
        return (f".venv/bin/python -m coverage run --rcfile={rc} -m pytest -q -p no:cacheprovider "
                f"--junitxml={OUT}/junit.xml; code=$?; .venv/bin/python -m coverage json "
                f"--rcfile={rc} -q --show-contexts -o {OUT}/report.json; exit $code")  # fmt: skip

    def read(self, tree: Path) -> Run | None:
        found = outcomes(tree / OUT / "junit.xml")
        return None if found is None else Run(found, executed(tree / OUT / "report.json", found))
