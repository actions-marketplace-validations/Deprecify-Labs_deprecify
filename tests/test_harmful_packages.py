"""Packages and projects that were made to do harm: they are read, so reading must be safe."""

import io
import sys
import tarfile
import zipfile
from types import SimpleNamespace

import pytest

from deprecify.compare import compare
from deprecify.fix.locking import update
from deprecify.fix.make import Made
from deprecify.migrate import FileChange, MigrationReport
from deprecify.packages.used import Usage
from deprecify.registry import unpack
from deprecify.registry.contents import contents
from deprecify.registry.inside import Inside
from tests.registries import _pypi

BIG = 30_000_000


def wheel_get(files, broken=False):
    """A registry with one package, `web` 1.0, whose wheel holds `files`."""
    page, held = _pypi("web", "1.0", {"licence": "MIT", "files": files})
    body = next(iter(held.values()))
    if broken:
        body = b"PK" + b"\0" * (len(body) - 2)

    def get(host, path, span=""):
        if path.endswith("/json"):
            return page
        first, _, last = span.partition("-")
        return body[int(first) : int(last) + 1]

    return get


def test_a_file_that_unpacks_to_too_much_is_not_read():
    get = wheel_get({"web/__init__.py": "", "web-1.0.dist-info/entry_points.txt": "a" * BIG})
    with pytest.raises(ValueError, match="too big"):
        contents(get, "pypi", "web", "1.0")
    assert Inside(get)("pypi", "web", "1.0") is None  # an audit goes on without it


def test_a_broken_wheel_does_not_stop_an_audit(tmp_path):
    get = wheel_get({"web/__init__.py": "x = 1\n"}, broken=True)
    with pytest.raises(zipfile.BadZipFile):
        contents(get, "pypi", "web", "1.0")
    assert Inside(get)("pypi", "web", "1.0") is None
    usage = Usage(SimpleNamespace(found={}))
    said = compare(tmp_path, usage, "pypi", "web", "1.0", "1.0", get)
    assert said.why.startswith("The two versions couldn't be compared")


def test_an_npm_package_is_read_up_to_a_limit(monkeypatch):
    held = io.BytesIO()
    with tarfile.open(fileobj=held, mode="w:gz") as archive:
        for name, size in (("package/LICENSE", 10), ("package/big.bin", 5_000_000)):
            member = tarfile.TarInfo(name)
            member.size = size
            archive.addfile(member, io.BytesIO(b"a" * size))
        link = tarfile.TarInfo("package/LICENSE.md")
        link.type, link.linkname = tarfile.SYMTYPE, "/etc/passwd"
        archive.addfile(link)
    body = held.getvalue()
    assert [name for name, _ in unpack.tarred(body, lambda name: "LICENSE" in name)] == [
        "package/LICENSE"
    ]
    monkeypatch.setattr(unpack, "ALL", 1_000_000)
    with pytest.raises(ValueError, match="too big"):
        list(unpack.tarred(body, lambda name: True))


@pytest.mark.skipif(sys.platform == "win32", reason="links need more rights on Windows")
@pytest.mark.parametrize("when", ["before", "during"])
def test_a_lockfile_that_is_a_link_is_never_followed(tmp_path, when):
    """The container can leave a link where the lockfile was. Reading it would put a file of this
    computer in the change, and writing to it would change that file."""
    secret = tmp_path / "outside.txt"
    secret.write_text("made-up secret\n", encoding="utf-8")
    original, work = tmp_path / "copy", tmp_path / "work"
    original.mkdir()
    work.mkdir()
    (original / "package.json").write_text('{"dependencies": {"left": "1.0.0"}}', encoding="utf-8")
    lock = original / "yarn.lock"
    if when == "before":
        lock.symlink_to(secret)
    else:
        lock.write_text("# yarn lockfile v1\n\nleft@1.0.0:\n", encoding="utf-8")

    def run(tree, script, **_):
        (tree / "yarn.lock").unlink()
        (tree / "yarn.lock").symlink_to(secret)
        return SimpleNamespace(code=0, output="")

    change = FileChange("package.json", "", '{"dependencies": {"left": "2.0.0"}}', ["upgrade"])
    report = MigrationReport(str(original), [])
    report.changes = [change]
    made = Made(report, locks=["yarn.lock"])
    update(made, SimpleNamespace(run=run), work, lambda said: None)
    assert [c.file for c in made.report.changes] == ["package.json"]
    assert made.hand and made.hand[0]["file"] == "yarn.lock"  # a person gets the command
    assert secret.read_text(encoding="utf-8") == "made-up secret\n"
