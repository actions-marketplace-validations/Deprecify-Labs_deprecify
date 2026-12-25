"""Will an upgrade break the code? Two versions of a package, by the names this code uses."""

import ast
from collections import defaultdict

import pytest

from deprecify.compare import compare
from deprecify.compare.uses import _Python, uses
from deprecify.packages.imports import ImportFinder
from deprecify.packages.used import Usage
from deprecify.registry import web
from deprecify.scanner.files import language_of


def used(root):
    finder = ImportFinder()
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        file = path.relative_to(root).as_posix()
        finder(path.read_text(encoding="utf-8"), file, language_of(path.name)[0])
    return Usage(finder)


def ask(root, ecosystem, name, have="1.0", to="2.0"):
    return compare(root, used(root), ecosystem, name, have, to, web.get)


def names(text, *modules):
    found = defaultdict(list)
    _Python(modules, "a.py", found).visit(ast.parse(text))
    return {name: [line for _, line in at] for name, at in found.items()}


def test_the_names_that_python_code_uses():
    code = """import web as w
import web.deep
from web import Client, tools as t
from web.old import *
w.get(1).then
web.deep.run()
t.fast.now()
Client.make()
other.get()
"""
    assert names(code, "web") == {
        "web": [1], "web.deep": [2], "web.Client": [3], "web.tools": [3], "web.old": [4],
        "web.get": [5], "web.deep.run": [6], "web.tools.fast.now": [7], "web.Client.make": [8],
    }  # fmt: skip


def test_python(tmp_path, registry):
    old = {"web/__init__.py": "from .api import *\nfrom .a import Gone\nVERSION = 1\n",
           "web/api.py": "def get(): ...\nclass Client: ...\n", "web/a.py": "class Gone: ...",
           "web/moved.py": ""}  # fmt: skip
    new = {"web/__init__.py": "from .api import *\nVERSION = 2\n",
           "web/api.py": "def get(): ...\nclass Client: ...\n"}  # fmt: skip
    registry(pypi={"web-kit": {"1.0": {"files": old}, "2.0": {"files": new}}})
    code = "import web\nimport web.moved\nfrom web import Client, Gone\nweb.get()\nweb.never()\n"
    (tmp_path / "app.py").write_text(code, encoding="utf-8")
    found = ask(tmp_path, "pypi", "web-kit")
    assert [(g["name"], g["places"]) for g in found.gone] == [
        ("web.Gone", [{"file": "app.py", "line": 3}]),
        ("web.moved", [{"file": "app.py", "line": 2}]),
    ]
    assert (found.looked, found.lines, found.why) == (5, 2, "")  # `never` wasn't there before


def test_a_python_package_that_loads_names_lazily_is_never_blamed(tmp_path, registry):
    lazy = {"web/__init__.py": "def __getattr__(name): ...\n"}
    registry(pypi={"web": {"1.0": {"files": {"web/__init__.py": "x = 1\n"}},
                           "2.0": {"files": lazy}}})  # fmt: skip
    (tmp_path / "app.py").write_text("import web\nweb.x\n", encoding="utf-8")
    assert ask(tmp_path, "pypi", "web").gone == []


def test_javascript(tmp_path, registry):
    old = {"dist/index.d.ts": "export declare class Storage {}\nexport { a as run, type Kind };",
           "dist/index.js": "exports.old = 1; module.exports = { classic: 1 }"}  # fmt: skip
    new = {"dist/index.d.ts": "export declare class Storage {}\nexport interface Kind {}"}
    registry(npm={"@a/store": {"1.0": {"files": old}, "2.0": {"files": new}}})
    code = """import def, { Storage, run as go, type Kind } from "@a/store"
const { old, classic: c } = require("@a/store/deep")
import { run } from "@a/store-other"
"""
    (tmp_path / "app.ts").write_text(code, encoding="utf-8")
    found = ask(tmp_path, "npm", "@a/store")
    assert [(g["name"], len(g["places"])) for g in found.gone] == [
        ("classic", 1), ("old", 1), ("run", 1)]  # fmt: skip
    assert found.looked == 5


def test_java(tmp_path, registry):
    registry(maven={"org.x:y": {"1.0": {"classes": ["org/x/Old", "org/x/Kept$Inner"]},
                                "2.0": {"classes": ["org/x/Kept$Inner"]}}})  # fmt: skip
    code = "import org.x.Old;\nimport org.x.Kept.Inner;\nimport org.x.*;\n"
    (tmp_path / "A.java").write_text(code, encoding="utf-8")
    found = uses(tmp_path, "maven", (), ["A.java"])
    assert found == {"org.x.Old": [("A.java", 1)], "org.x.Kept.Inner": [("A.java", 2)]}


@pytest.mark.parametrize(
    ("stocked", "why"),
    [
        ({"1.0": {"files": {"web/__init__.py": "x = 1"}}, "2.0": {}}, "without building it"),
        ({}, "No name of this package was found"),
    ],
)
def test_it_says_when_it_cannot_tell(tmp_path, registry, stocked, why):
    registry(pypi={"web": stocked} if stocked else {})
    (tmp_path / "app.py").write_text("import web\nweb.x\n", encoding="utf-8")
    found = ask(tmp_path, "pypi", "web")
    assert why in found.why and found.gone == []


def test_no_internet_is_no_answer(tmp_path):
    (tmp_path / "app.py").write_text("import web\nweb.x\n", encoding="utf-8")
    assert "no internet in tests" in ask(tmp_path, "pypi", "web").why
