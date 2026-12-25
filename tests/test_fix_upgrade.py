"""Moving a package to another version, or out: the edit in every kind of manifest, and the
command for every kind of lockfile."""

import json
import tomllib

import pytest

from deprecify.audit.problem import Problem
from deprecify.fix.upgrade import Step, edit, ranges, steps
from deprecify.fix.upgrade.locks import forget, lock
from deprecify.fix.upgrade.manifest import by_hand
from deprecify.fix.upgrade.which import affected

GOOD = {"1.2.0": "1.2.4"}


def pypi(name="web-kit", fixes=GOOD, remove=False):
    return Step("pypi", name, dict(fixes), remove)


def npm(name="web-kit", fixes=GOOD, remove=False):
    return Step("npm", name, dict(fixes), remove)


@pytest.mark.parametrize(("asked", "to", "new"), [
    ("==1.2.0", "1.2.4", "==1.2.4"), ("~=1.2.0", "2.0.1", "~=2.0.1"),
    (">=1.0,<1.2.3", "1.2.4", ">=1.2.4"),
    (">=1.0", "1.2.4", None), ("", "1.2.4", None), ("*", "1.2.4", None), ("^1.2.0", "1.2.4", None),
    ("^1.2.0", "2.0.0", "^2.0.0"), ("~1.2", "1.3.0", "~1.3.0"), ("1.2.0", "1.2.4", "1.2.4"),
    ("^0.3.1", "0.4.0", "^0.4.0"), ("==1.2.*", "1.3.0", ">=1.3.0"), ("what?", "1.2.4", None),
])  # fmt: skip
def test_what_a_python_manifest_asks_for(asked, to, new):
    assert ranges.python(asked, to) == new


@pytest.mark.parametrize(("asked", "to", "new"), [
    ("1.2.0", "1.2.4", "1.2.4"), ("^1.2.0", "1.2.4", None), ("^1.2.0", "2.0.0", "^2.0.0"),
    ("~1.2.0", "1.3.0", "~1.3.0"), (">=1.0.0", "2.0.0", None), ("*", "2.0.0", None),
    ("1.x || 2.x", "3.0.0", "^3.0.0"), ("1", "1.2.4", None), ("1", "2.0.0", "^2.0.0"),
    ("^0.0.3", "0.0.4", "^0.0.4"), ("latest", "2.0.0", None),
])  # fmt: skip
def test_what_a_node_manifest_asks_for(asked, to, new):
    assert ranges.node(asked, to) == new


def test_a_project_on_two_majors_stays_on_both():
    step = npm(fixes={"6.5.2": "6.5.4", "6.9.0": "6.15.3", "7.0.0": "7.1.1"})
    found = [step.to(asked) for asked in ("6.5.2", "^6.9.0", "~7.0.0")]
    assert found == ["6.5.4", "6.15.3", "7.1.1"]
    assert step.highest == "7.1.1"


@pytest.mark.parametrize(("file", "before", "after"), [
    ("requirements.txt", "web-kit==1.2.0  # ours\nweb-kit-more==1.2.0\n",
     "web-kit==1.2.4  # ours\nweb-kit-more==1.2.0\n"),
    ("requirements/dev.txt", "Web_Kit[fast]==1.2.0 ; python_version > '3.8'\n",
     "Web_Kit[fast]==1.2.4 ; python_version > '3.8'\n"),
    ("pyproject.toml", '[project]\ndependencies = [\n  "web-kit==1.2.0",\n]\n',
     '[project]\ndependencies = [\n  "web-kit==1.2.4",\n]\n'),
    ("pyproject.toml", '[tool.poetry.dependencies]\nweb-kit = "1.2.0"\n',
     '[tool.poetry.dependencies]\nweb-kit = "1.2.4"\n'),
    ("requirements.txt", "web-kit==1.2.0 \\\n    --hash=sha256:aa\n",
     "web-kit==1.2.0 \\\n    --hash=sha256:aa\n"),  # only pip-compile can write the hash
])  # fmt: skip
def test_python_manifests(file, before, after):
    assert edit(before, file, pypi()) == after


def test_package_json_only_in_its_dependency_tables():
    text = json.dumps({"name": "shop", "version": "1.2.0", "web-kit": "1.2.0",
                       "dependencies": {"web-kit": "1.2.0", "web-kit-more": "1.2.0"},
                       "devDependencies": {"web-kit": "~1.1.0"}}, indent=2)  # fmt: skip
    after = json.loads(edit(text, "app/package.json", npm()))
    assert after["dependencies"] == {"web-kit": "1.2.4", "web-kit-more": "1.2.0"}
    assert after["devDependencies"] == {"web-kit": "~1.2.4"}
    assert (after["version"], after["web-kit"]) == ("1.2.0", "1.2.0")
    assert edit(text, "package-lock.json", npm()) == text  # npm writes that one


CATALOG = 'kit = { module = "org.shop:kit", version.ref = "kit" }\n'
POM = """<project>
  <properties><kit.version>1.2.0</kit.version></properties>
  <dependencies>
    <dependency><groupId>org.shop</groupId><artifactId>kit</artifactId>
      <version>{version}</version></dependency>
    <dependency><groupId>org.shop</groupId><artifactId>other</artifactId>
      <version>1.2.0</version></dependency>
  </dependencies>
</project>
"""


@pytest.mark.parametrize(("file", "before", "after"), [
    ("pom.xml", POM.format(version="1.2.0"), POM.format(version="1.2.4")),
    ("pom.xml", POM.format(version="${kit.version}"),
     POM.format(version="${kit.version}").replace("<kit.version>1.2.0", "<kit.version>1.2.4")),
    ("build.gradle", "implementation 'org.shop:kit:1.2.0'\nimplementation 'org.shop:kits:1.2.0'\n",
     "implementation 'org.shop:kit:1.2.4'\nimplementation 'org.shop:kits:1.2.0'\n"),
    ("build.gradle", "compile group: 'org.shop', name: 'kit', version: '1.2.0'\n",
     "compile group: 'org.shop', name: 'kit', version: '1.2.4'\n"),
    ("gradle/libs.versions.toml",
     '[versions]\nkit = "1.2.0"\n[libraries]\n' + CATALOG,
     '[versions]\nkit = "1.2.4"\n[libraries]\n' + CATALOG),
    ("gradle/libs.versions.toml",
     '[libraries]\nkit = { group = "org.shop", name = "kit", version = "1.2.0" }\n',
     '[libraries]\nkit = { group = "org.shop", name = "kit", version = "1.2.4" }\n'),
])  # fmt: skip
def test_java_builds(file, before, after):
    assert edit(before, file, Step("maven", "org.shop:kit", dict(GOOD))) == after


@pytest.mark.parametrize(("file", "before", "after"), [
    ("requirements.txt", "a==1\nweb_kit[fast]==1.2.0 \\\n    --hash=sha256:aa\nweb-kit-more==1\n",
     "a==1\nweb-kit-more==1\n"),
    ("pyproject.toml", '[project]\ndependencies = [\n  "a",\n  "web-kit>=1",  # why\n  "b",\n]\n',
     '[project]\ndependencies = [\n  "a",\n  "b",\n]\n'),
    ("pyproject.toml", '[project]\ndependencies = ["a", "web-kit>=1"]\n',
     '[project]\ndependencies = ["a"]\n'),
    ("pyproject.toml", '[project]\ndependencies = ["web-kit>=1"]\n',
     '[project]\ndependencies = ["web-kit>=1"]\n'),
    ("pyproject.toml",
     '[tool.poetry.dependencies]\nweb-kit = "^1"\n\n[tool.poetry.scripts]\nweb-kit = "a:b"\n',
     '[tool.poetry.dependencies]\n\n[tool.poetry.scripts]\nweb-kit = "a:b"\n'),
    ("Pipfile", '[packages]\nweb-kit = "*"\na = "*"\n', '[packages]\na = "*"\n'),
])  # fmt: skip
def test_taking_a_python_package_out(file, before, after):
    found = edit(before, file, pypi(remove=True))
    if after == before and file == "pyproject.toml":  # the only one in the list
        assert tomllib.loads(found)["project"]["dependencies"] in ([], ["web-kit>=1"])
        return
    assert found == after


@pytest.mark.parametrize(
    "order", [["web-kit", "a"], ["a", "web-kit"], ["a", "web-kit", "b"], ["web-kit"]]
)
def test_taking_an_npm_package_out(order):
    text = json.dumps({"scripts": {"web-kit": "x"}, "dependencies": dict.fromkeys(order, "1.0.0")},
                      indent=2)  # fmt: skip
    after = json.loads(edit(text, "package.json", npm(remove=True)))
    assert list(after["dependencies"]) == [name for name in order if name != "web-kit"]
    assert after["scripts"] == {"web-kit": "x"}


def test_a_compiled_requirements_file_gets_its_own_command():
    text = ("#\n# This file is autogenerated by pip-compile with Python 3.12\n"
            "# by the following command:\n#\n"
            "#    pip-compile --output-file=requirements.txt in.txt\n"
            "#\nweb-kit==1.2.0\n")  # fmt: skip
    assert by_hand(text, "requirements.txt", pypi()) == (
        'pip-compile --upgrade-package "web-kit==1.2.4" --output-file=requirements.txt in.txt'
    )
    assert by_hand(text, "requirements.txt", pypi("other")) == ""
    assert by_hand("web-kit==1.2.0\n", "requirements.txt", pypi()) == ""


def test_steps_are_one_for_each_package():
    def problem(have, to, name="Web_Kit"):
        return Problem("x", "security", "high", "t", name, "why",
                       package={"ecosystem": "pypi", "name": name}, upgrade={have: to})  # fmt: skip

    [step] = steps([problem("1.2.0", "1.2.4"), problem("1.2.0", "1.10.0", "web-kit"),
                    problem("2.0", "2.1", "web.kit")])  # fmt: skip
    assert step.fixes == {"1.2.0": "1.10.0", "2.0": "2.1"}  # 1.10 is higher than 1.2.4
    assert steps([Problem("x", "shutdown", "high", "t", "s", "why")]) == []


LOCKS = {
    "uv.lock": ("", "uv lock -q --upgrade-package web-kit==1.2.4"),
    "poetry.lock": ("# This file is automatically @generated by Poetry 1.8.3\n",
                    "poetry==1.8.3 poetry update --lock web-kit"),
    "package-lock.json": ("{}", "npm update web-kit --package-lock-only --ignore-scripts"),
    "pnpm-lock.yaml": ("lockfileVersion: '9.0'\n",
                       "pnpm update -r --no-save --depth Infinity web-kit"),
}  # fmt: skip


@pytest.mark.parametrize("name", LOCKS)
def test_the_command_for_each_lockfile(tmp_path, name):
    text, part = LOCKS[name]
    (tmp_path / name).write_text(text, encoding="utf-8")
    plan = lock(tmp_path, name, [pypi(), npm()])
    assert part in plan.script and plan.image and "web-kit" in plan.hand
    assert plan.script.count("web-kit") <= 2  # the other registry's package isn't asked for


@pytest.mark.parametrize("name", ["Pipfile.lock", "pdm.lock"])
def test_some_lockfiles_are_for_a_person(tmp_path, name):
    (tmp_path / name).write_text("{}", encoding="utf-8")
    plan = lock(tmp_path, name, [pypi()])
    assert plan.image == "" and "web-kit" in plan.hand


def test_a_package_name_cant_run_a_command(tmp_path):
    (tmp_path / "package-lock.json").write_text("{}", encoding="utf-8")
    plan = lock(tmp_path, "package-lock.json", [npm("x; touch /tmp/no")])
    assert "'x; touch /tmp/no'" in plan.script and "'x; touch /tmp/no'" in plan.hand


YARN = """# yarn lockfile v1


qs@6.5.2, qs@~6.5.0:
  version "6.5.2"
  resolved "https://registry.yarnpkg.com/qs/-/qs-6.5.2.tgz#aa"

qs-more@1:
  version "1.0.0"
"""


def test_yarn_forgets_only_the_package_that_moves():
    after = forget(YARN, [npm("qs")])
    assert "qs-more@1" in after and "6.5.2" not in after


def test_which_lockfiles_a_change_reaches(tmp_path):
    for folder, version in (("a", "1.2.0"), ("b", "1.2.9")):
        (tmp_path / folder).mkdir()
        body = {
            "lockfileVersion": 3,
            "packages": {"": {}, "node_modules/web-kit": {"version": version}},
        }
        (tmp_path / folder / "package-lock.json").write_text(json.dumps(body), encoding="utf-8")
    locks = {"a/package-lock.json": "npm", "b/package-lock.json": "npm"}
    assert affected(tmp_path, locks, [npm()], []) == ["a/package-lock.json"]  # b has a good one
    assert affected(tmp_path, locks, [npm()], ["b/package.json"]) == list(locks)
    assert affected(tmp_path, locks, [npm(remove=True)], []) == list(locks)
