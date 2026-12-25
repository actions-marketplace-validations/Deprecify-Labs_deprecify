"""Packages that nothing uses, and the language versions a project runs on."""

from datetime import date

import pytest

from deprecify.audit import audit
from deprecify.packages.groups import group
from deprecify.packages.imports import ImportFinder
from deprecify.packages.main_names import main_names, mark_dev
from deprecify.packages.model import Inventory, Package
from deprecify.packages.private import mark_private
from deprecify.packages.tree import fill
from deprecify.packages.used import Usage
from deprecify.registry import Facts
from deprecify.registry.model import About
from deprecify.runtimes import find, runtimes
from deprecify.runtimes.versions import short

DAY = date(2026, 12, 25)


def put(root, **files):
    for name, text in files.items():
        path = root / name.replace("__", "/").replace("_DOT_", ".")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def wheel(*modules, **more):
    return {"1.0": {"licence": "MIT", "files": {f"{m}/__init__.py": "" for m in modules} | more}}


def idle(root):
    return [p.subject for p in audit(root, as_of=DAY, remember=False).problems if p.remove]


@pytest.fixture
def shop(tmp_path, registry):
    """Six packages, each saved from "unused" in its own way, and one that nothing uses."""
    points = {"plug-1.0.dist-info/entry_points.txt": "[flask.commands]\na = b\n"}
    command = {"cmd-1.0.dist-info/entry_points.txt": "[console_scripts]\nrun-it = a:b\n"}
    registry(
        pypi={
            "imported": wheel("other_name"), "named": wheel("named"), "needed": wheel("needed"),
            "asks": {"1.0": {"licence": "MIT", "needs": ["needed"], "files": {"asks.py": ""}}},
            "plug": wheel("plug", **points), "cmd": wheel("cmd", **command),
            "sourceonly": {"1.0": {"licence": "MIT"}}, "idle": wheel("idle"),
        }
    )  # fmt: skip
    names = ["imported", "named", "needed", "asks", "plug", "cmd", "sourceonly", "idle"]
    return put(
        tmp_path,
        **{"requirements_DOT_txt": "\n".join(f"{n}==1.0" for n in names),
           "app_DOT_py": "import other_name.x\nimport asks\nload('named')\n",
           "Makefile": "go:\n\trun-it --fast\n"},
    )  # fmt: skip


def test_five_ways_out_and_one_unused_package(shop):
    assert idle(shop) == ["idle"]
    [problem] = [p for p in audit(shop, as_of=DAY, remember=False).problems if p.remove]
    assert (problem.id, problem.severity) == ("unused:pypi:idle", "low")
    assert problem.title == "idle is never used" and problem.fix == "Take idle out."
    assert [(p.file, p.line) for p in problem.places] == [("requirements.txt", 8)]


def test_documents_do_not_use_a_package_and_settings_do(shop):
    (shop / "README.md").write_text("pip install idle", encoding="utf-8")
    assert idle(shop) == ["idle"]
    (shop / "settings.yaml").write_text("backend: idle", encoding="utf-8")
    assert idle(shop) == []


def test_nothing_is_called_unused_when_files_are_left_out(shop):
    (shop / ".git").mkdir()
    (shop / ".git" / "config").write_text("[core]\n\tsparseCheckout = true\n", encoding="utf-8")
    assert idle(shop) == []


def test_without_the_registry_nothing_is_called_unused(tmp_path):
    put(tmp_path, requirements_DOT_txt="idle==1.0\n")
    result = audit(tmp_path, as_of=DAY, remember=False)
    assert not result.problems and result.checked == ("shutdown", "code")
    assert "couldn't be looked up" in result.stock.facts.note


def test_what_the_app_needs_and_what_its_developers_need(tmp_path):
    put(
        tmp_path,
        pyproject_DOT_toml='[project]\ndependencies = ["Web-Kit>=1"]\n[dependency-groups]\n'
        'dev = ["lint"]\n',
        package_DOT_json='{"dependencies": {"left": "1"}, "devDependencies": {"tool": "1"}}',
        **{"requirements-dev_DOT_txt": "lint\n", "docs__requirements_DOT_txt": "theme\n"},
    )
    files = [p for p in tmp_path.rglob("*") if p.is_file()]
    needed = main_names(tmp_path, files)
    assert set(needed) == {("pypi", "web-kit"), ("npm", "left")}
    packages = [
        Package("pypi", "web-kit", "1", "uv.lock", id="a", requires=["b"]),
        Package("pypi", "parser", "1", "uv.lock", id="b"),
        Package("pypi", "lint", "1", "uv.lock", id="c"),
        Package("pypi", "lint", "1", "other.lock", id="c"),
    ]
    mark_dev(Inventory(packages), needed, {"uv.lock", "other.lock"})
    assert [p.dev for p in packages] == [False, False, True, False]  # nobody can tell for the last


def test_private_registries(tmp_path):
    put(
        tmp_path,
        _DOT_npmrc="@acme:registry=https://npm.acme.example/\nregistry=https://registry.npmjs.org/",
        web__requirements_DOT_txt="--index-url https://pypi.acme.example/simple\nsecret==1\n",
        requirements_DOT_txt="--extra-index-url https://pypi.acme.example/simple\nopen==1\n",
    )
    packages = [
        Package("npm", "@acme/ui", "1", "package-lock.json"),
        Package("npm", "left", "1", "package-lock.json"),
        Package("pypi", "secret", "1", "web/requirements.txt"),
        Package("pypi", "open", "1", "requirements.txt"),
    ]
    mark_private(tmp_path, Inventory(packages))
    assert [p.public for p in packages] == [False, True, False, True]
    put(tmp_path, _DOT_npmrc="registry=https://npm.acme.example/")
    mark_private(tmp_path, Inventory(packages))
    assert [p.public for p in packages] == [False, False, False, True]


def test_a_frozen_file_says_what_brought_in_what(tmp_path):
    packages = [Package("pypi", n, "1", "requirements.txt", direct=True) for n in ("web", "parse")]
    facts = Facts({("pypi", "web", "1"): About("MIT", ("parse",))})
    inventory = Inventory(packages)
    fill(inventory, facts, Usage(ImportFinder()))
    assert packages[0].requires == ["parse"] and [p.direct for p in packages] == [True, False]
    assert inventory.roots == {"requirements.txt": ["web"]}


@pytest.mark.parametrize(
    ("language", "text", "version"),
    [("python", "3.9.18-slim", "3.9"), ("python", "3", ""), ("python", ">=3.9", ""),
     ("node", "v18.2.0", "18"), ("node", "lts/*", ""), ("java", "1.8", "8"),
     ("java", "temurin-17.0.3", "17")],
)  # fmt: skip
def test_how_versions_are_written(language, text, version):
    assert short(language, text) == version


def test_where_versions_are_named(tmp_path):
    put(
        tmp_path,
        Dockerfile="FROM --platform=linux/amd64 docker.io/library/python:3.9-slim AS base\n",
        _DOT_nvmrc="v18\n",
        pom_DOT_xml="<java.version>1.8</java.version>",
        _DOT_github__workflows__ci_DOT_yml="with:\n  python-version: ['3.8', '3.13']\n",
    )
    found = {(r.language, r.version): r.places for r in find(tmp_path)}
    assert found == {
        ("python", "3.9"): [("Dockerfile", 1)],
        ("python", "3.13"): [(".github/workflows/ci.yml", 2)],  # 3.8 is only tested as well
        ("node", "18"): [(".nvmrc", 1)],
        ("java", "8"): [("pom.xml", 1)],
    }
    problems = {p.id: p for p in audit(tmp_path, as_of=DAY, remember=False).problems}
    old = problems["outdated:python-3.9"]
    assert (old.severity, old.when, old.due) == ("high", "Support ended", "2025-10-31")
    assert old.title == "Python 3.9 gets no more security updates"
    assert old.source.startswith("https://devguide.python.org/")
    assert "outdated:python-3.13" not in problems


def test_a_version_that_ends_soon(tmp_path):
    put(tmp_path, _DOT_nvmrc="22")
    ends = runtimes()["node"].ends["22"]

    def on(days):
        day = date.fromordinal(ends.toordinal() - days)
        return [(p.severity, p.when) for p in audit(tmp_path, as_of=day, remember=False).problems]

    assert on(181) == [] and on(180) == [("low", "180 days left")]
    assert on(90) == [("medium", "90 days left")] and on(0) == [("medium", "Ends today")]
    assert on(-1) == [("high", "Support ended")]


def test_every_language_moves_to_a_version_that_is_supported():
    for about in runtimes().values():
        assert about.ends[about.newest] > max(DAY, date.today()), about.title
        assert about.source.startswith("https://")


def test_groups():
    assert [group(n) for n in ("openai", "fastapi", "pytest-asyncio", "never-heard-of-it")] == \
           ["AI", "Web", "Tools", "Other"]  # fmt: skip
