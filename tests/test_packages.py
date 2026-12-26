"""Lockfiles and manifests: which packages a repository uses, and what brought each one in."""

import json
import time
from pathlib import Path

import pytest

from deprecify.models import Dependency
from deprecify.packages import read
from deprecify.packages.imports import ImportFinder
from deprecify.packages.lines import Lines
from deprecify.packages.manifests import exact
from deprecify.packages.paths import Paths
from deprecify.packages.used import Usage
from deprecify.scanner.files import walk

UV = """version = 1
[[package]]
name = "shop"
source = { editable = "." }
dependencies = [{ name = "Web-Kit" }]
[package.dev-dependencies]
dev = [{ name = "checker" }]
[[package]]
name = "web-kit"
version = "1.2.0"
source = { registry = "https://pypi.org/simple" }
dependencies = [{ name = "parser" }]
[[package]]
name = "parser"
version = "0.3"
source = { registry = "https://pypi.org/simple" }
[[package]]
name = "checker"
version = "9.0"
source = { registry = "https://packages.example.com/simple" }
"""
POETRY = """[[package]]
name = "Web-Kit"
version = "1.2.0"
groups = ["main"]
[package.dependencies]
parser = ">=0.3"
[[package]]
name = "parser"
version = "0.3"
groups = ["main"]
[[package]]
name = "checker"
version = "9.0"
groups = ["dev"]
[package.source]
type = "legacy"
url = "https://packages.example.com/simple"
"""
PIPFILE = {
    "default": {"web-kit": {"version": "==1.2.0"}, "parser": {"version": "==0.3"}},
    "develop": {"checker": {"version": "==9.0", "git": "https://example.com/x.git"}},
}
NPM = "https://registry.npmjs.org/"
PACKAGE_LOCK_3 = {"lockfileVersion": 3, "packages": {
    "": {"name": "shop", "dependencies": {"web-kit": "^1"}, "devDependencies": {"checker": "9"}},
    "node_modules/web-kit": {"version": "1.2.0", "resolved": f"{NPM}web-kit", "license": "MIT",
                             "dependencies": {"parser": "*"}},
    "node_modules/web-kit/node_modules/parser": {"version": "0.3.0", "resolved": f"{NPM}parser"},
    "node_modules/checker": {"version": "9.0.0", "dev": True,
                             "resolved": "https://npm.example.com/checker"}}}  # fmt: skip
PACKAGE_LOCK_1 = {"name": "shop", "lockfileVersion": 1, "dependencies": {
    "web-kit": {"version": "1.2.0", "requires": {"parser": "*"},
                "dependencies": {"parser": {"version": "0.3.0"}}},
    "checker": {"version": "9.0.0", "dev": True,
                "resolved": "https://npm.example.com/checker"}}}  # fmt: skip
YARN_1 = """# yarn lockfile v1


checker@9:
  version "9.0.0"
  resolved "https://npm.example.com/checker.tgz"

"parser@*", parser@^0.3.0:
  version "0.3.0"
  resolved "https://registry.yarnpkg.com/parser.tgz"

web-kit@^1.0.0:
  version "1.2.0"
  resolved "https://registry.yarnpkg.com/web-kit.tgz"
  dependencies:
    parser "*"
"""
YARN_4 = """__metadata:
  version: 8

"parser@npm:*":
  version: 0.3.0
  resolution: "parser@npm:0.3.0"
  linkType: hard

"shop@workspace:.":
  version: 0.0.0-use.local
  resolution: "shop@workspace:."
  dependencies:
    web-kit: "npm:^1.0.0"
  linkType: soft

"web-kit@npm:^1.0.0":
  version: 1.2.0
  resolution: "web-kit@npm:1.2.0"
  dependencies:
    parser: "npm:*"
  linkType: hard
"""
PNPM_9 = """lockfileVersion: '9.0'
importers:
  .:
    dependencies:
      web-kit: {specifier: ^1, version: 1.2.0(peer@2.0.0)}
    devDependencies:
      checker: {specifier: '9', version: 9.0.0}
packages:
  web-kit@1.2.0: {resolution: {integrity: x}}
  parser@0.3.0: {resolution: {integrity: x}}
  checker@9.0.0: {resolution: {tarball: https://npm.example.com/checker.tgz}}
snapshots:
  web-kit@1.2.0(peer@2.0.0):
    dependencies: {parser: 0.3.0}
  parser@0.3.0: {}
  checker@9.0.0: {}
"""
PNPM_6 = """lockfileVersion: '6.0'
dependencies:
  web-kit: {specifier: ^1, version: 1.2.0}
packages:
  /web-kit@1.2.0:
    resolution: {integrity: x}
    dependencies: {parser: 0.3.0}
  /parser@0.3.0: {resolution: {integrity: x}}
  /checker@9.0.0:
    resolution: {tarball: https://npm.example.com/checker.tgz}
    dev: true
"""
PACKAGE_JSON = {"name": "shop", "dependencies": {"web-kit": "^1.0.0"}}
PYPROJECT = '[project]\nname = "shop"\ndependencies = ["web-kit>=1"]\n'


def inventory(root: Path, **files):
    for name, body in files.items():
        path = root / name.replace("__", "/").replace("_DOT_", ".").replace("_DASH_", "-")
        path.parent.mkdir(parents=True, exist_ok=True)
        text = body if isinstance(body, str) else json.dumps(body, indent=2)
        path.write_text(text, encoding="utf-8")
    return read(root, walk(root, ())[1])


LOCKS = {
    "uv_DOT_lock": UV, "poetry_DOT_lock": POETRY, "Pipfile_DOT_lock": PIPFILE,
    "package_DASH_lock_DOT_json": PACKAGE_LOCK_3, "npm_DASH_shrinkwrap_DOT_json": PACKAGE_LOCK_1,
    "yarn_DOT_lock": YARN_1, "pnpm_DASH_lock_DOT_yaml": PNPM_9,
}  # fmt: skip


@pytest.mark.parametrize("name", LOCKS)
def test_every_lockfile_tells_the_same_story(tmp_path, name):
    found = inventory(tmp_path, **{name: LOCKS[name]})
    names = {p.name.lower(): p for p in found.packages}
    assert set(names) == {"web-kit", "parser", "checker"} and found.errors == []
    assert names["web-kit"].version == "1.2.0" and names["parser"].version in ("0.3", "0.3.0")
    assert names["web-kit"].public and names["parser"].public and not names["checker"].public
    if name != "Pipfile_DOT_lock":
        assert names["web-kit"].requires == [names["parser"].id]
    if name not in ("uv_DOT_lock", "yarn_DOT_lock"):  # those don't say
        assert names["checker"].dev and not names["parser"].dev


@pytest.mark.parametrize("text", [YARN_4, PNPM_6])
def test_the_other_formats_of_yarn_and_pnpm(tmp_path, text):
    name = "yarn_DOT_lock" if "__metadata" in text else "pnpm_DASH_lock_DOT_yaml"
    found = inventory(tmp_path, **{name: text})
    names = {p.name: p for p in found.packages}
    assert names["web-kit"].requires == [names["parser"].id]
    assert "shop" not in names


@pytest.mark.parametrize("name", LOCKS)
def test_the_way_to_a_package_and_its_line(tmp_path, name):
    manifest = {"pyproject_DOT_toml": PYPROJECT, "package_DOT_json": PACKAGE_JSON}
    found = inventory(tmp_path, **{name: LOCKS[name]}, **manifest)
    parser = next(p for p in found.packages if p.name == "parser")
    if name != "Pipfile_DOT_lock":
        assert [p.name.lower() for p in Paths(found).to(parser)] == ["web-kit", "parser"]
    line = Lines(tmp_path).of(parser)
    text = (tmp_path / parser.file).read_text(encoding="utf-8").splitlines()[line - 1]
    assert "parser" in text


def test_an_npm_package_with_another_name(tmp_path):
    short = {"name": "long-name", "version": "1.0.0"}
    lock = {"packages": {"": {"dependencies": {"short": "*"}}, "node_modules/short": short}}
    found = inventory(tmp_path, package_DASH_lock_DOT_json=lock)
    assert [p.name for p in found.packages] == ["long-name"]
    classic = '"short@npm:long-name@^1":\n  version "1.0.0"\n'
    found = inventory(tmp_path / "yarn", yarn_DOT_lock=classic)
    assert [p.name for p in found.packages] == ["long-name"]


def test_gradle(tmp_path):
    text = "# made by gradle\norg.a:web:1.0=runtimeClasspath\norg.b:check:2.0=testRuntime\n"
    found = inventory(tmp_path, gradle_DOT_lockfile=text + "empty=\n")
    assert [(p.name, p.version, p.dev) for p in found.packages] == [
        ("org.a:web", "1.0", False), ("org.b:check", "2.0", True)]  # fmt: skip


def test_manifests_count_when_no_lockfile_has_the_package(tmp_path):
    found = inventory(
        tmp_path,
        requirements_DOT_txt="web-kit==1.2.0\nloose>=2\nshop\ninternal @ file:///srv/x\n",
        pyproject_DOT_toml='[project]\nname = "shop"\n',
        front__package_DOT_json={"dependencies": {"exact": "2.0.1", "range": "^3", "near": "*",
                                                  "mine": "workspace:*", "fork": "me/fork"}},
    )  # fmt: skip
    versions = {p.name: p.version for p in found.packages}
    assert versions == {"web-kit": "1.2.0", "loose": "", "exact": "2.0.1", "range": "", "near": ""}
    assert ("pypi", "shop") in found.own


def test_a_lockfile_covers_the_folders_below_it_only(tmp_path):
    lock = {"packages": {"node_modules/web-kit": {"version": "1.2.0"}}}
    found = inventory(
        tmp_path,
        app__package_DASH_lock_DOT_json=lock,
        app__package_DOT_json={"dependencies": {"web-kit": "1.0.0"}},
        other__package_DOT_json={"dependencies": {"web-kit": "1.1.0"}},
    )
    versions = {(p.file, p.version) for p in found.packages}
    assert versions == {("app/package-lock.json", "1.2.0"), ("other/package.json", "1.1.0")}


@pytest.mark.parametrize("name", LOCKS)
@pytest.mark.parametrize("body", ["{", "[[package]]\nversion = 1", "- 1\n- 2", "null", ""])
def test_a_broken_lockfile_never_stops_the_rest(tmp_path, name, body):
    found = inventory(tmp_path, **{name: body}, requirements_DOT_txt="web-kit==1.2.0\n")
    assert "web-kit" in {p.name for p in found.packages}


@pytest.mark.parametrize(
    "asked, pinned",
    [("==1.2.3", "1.2.3"), ("==2.0rc1", "2.0rc1"), ("==1.0.post1+local.2", "1.0.post1+local.2"),
     ("==1.*", ""), (">=1.2", ""), ("==1.2,<2", ""), ("==1.2..3", "")],
)  # fmt: skip
def test_the_version_that_a_manifest_pins(asked, pinned):
    assert exact(Dependency("a", asked, "requirements.txt")) == pinned


def test_a_long_version_in_a_bad_file_does_not_slow_the_scan_down():
    began = time.perf_counter()
    assert exact(Dependency("a", "==9" + "0" * 26 + "!", "requirements.txt")) == ""
    assert time.perf_counter() - began < 1


def test_imports_of_every_language():
    finder = ImportFinder()
    finder('"""import no"""\nimport yaml, os.path as p\nfrom google.cloud import storage\n'
           '# import no\ntext = "import no"\n', "a.py", "Python")  # fmt: skip
    finder('import React from "react";\nconst a = require("@scope/kit/deep");\n'
           'await import("lodash/fp");\nimport "./mine";\n', "b.ts", "TypeScript")  # fmt: skip
    finder("import com.stripe.Stripe;\nimport static org.junit.Assert.*;\n", "C.java", "Java")
    used = Usage(finder)
    assert used.places("pypi", "PyYAML") == [("a.py", 2)]
    assert used.places("pypi", "google-cloud-storage") == [("a.py", 3)]
    assert used.places("pypi", "google-cloud-pubsub") == []
    assert used.places("npm", "@scope/kit") == [("b.ts", 2)]
    assert used.places("npm", "lodash") == [("b.ts", 3)]
    assert used.places("maven", "com.stripe:stripe-java") == [("C.java", 1)]
    assert used.places("npm", "mine") == [] == used.places("pypi", "no")
