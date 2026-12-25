"""tools/advisories: OSV's records into the small list that Deprecify downloads."""

import json
import sys
import zipfile

import pytest

from deprecify.advisories.data import Book
from tools.advisories import build, osv
from tools.advisories.cvss import base_score, level


def record(id, package="thing", events=(), versions=(), registry="PyPI", **more):
    ranges = [{"type": "ECOSYSTEM", "events": list(events)}] if events else []
    affected = {"package": {"ecosystem": registry, "name": package}, "ranges": ranges,
                "versions": list(versions)}  # fmt: skip
    return {"id": id, "published": "2026-03-04T10:00:00Z", "affected": [affected], **more}


@pytest.fixture
def listed(tmp_path):
    def read(*records):
        with zipfile.ZipFile(tmp_path / "all.zip", "w") as packed:
            for number, item in enumerate(records):
                packed.writestr(f"{number}.json", json.dumps(item))
        return osv.read(tmp_path / "all.zip", "PyPI", "pypi")

    return read


FIXED = [{"introduced": "0"}, {"fixed": "2.0"}]


def test_one_row_for_a_problem_that_two_databases_describe(listed):
    ghsa = record("GHSA-aaaa", events=FIXED, aliases=["CVE-2026-1"], summary="It *leaks* `keys`",
                  database_specific={"severity": "MODERATE"})  # fmt: skip
    pysec = record("PYSEC-2026-9", events=[{"introduced": "0"}, {"fixed": "2.0"}],
                   aliases=["CVE-2026-1"], versions=["1.0", "3.5"])  # fmt: skip
    rows = listed(pysec, ghsa)["known"]
    assert rows == {
        "thing": [["GHSA-aaaa", "CVE-2026-1", "medium", "It leaks keys", "2026-03-04",
                   [["0", "2.0", ""]], ["3.5"]]]
    }  # fmt: skip


def test_names_are_the_registrys_own(listed):
    assert list(listed(record("GHSA-a", "Foo_Bar.baz", FIXED))["known"]) == ["foo-bar-baz"]


def test_what_is_left_out(listed):
    withdrawn = record("GHSA-a", events=FIXED, withdrawn="2026-04-01T00:00:00Z")
    elsewhere = record("GHSA-b", events=FIXED, registry="Go")
    unreadable = record("GHSA-c", events=[{"introduced": "0"}, {"fixed": "last Tuesday"}])
    assert listed(withdrawn, elsewhere, unreadable) == {"known": {}, "harmful": {}}


def test_several_stretches_in_any_order(listed):
    events = [
        {"introduced": "3.0"},
        {"fixed": "1.5"},
        {"introduced": "0"},
        {"last_affected": "3.2"},
    ]
    [[*_, ranges, _]] = listed(record("GHSA-a", events=events))["known"]["thing"]
    assert ranges == [["0", "1.5", ""], ["3.0", "", "3.2"]]


def test_harmful_packages(listed):
    whole = record("MAL-2026-1", "evil", [{"introduced": "0"}])
    one = record("MAL-2026-2", "good", versions=["6.6.6"])
    harmful = listed(whole, one)["harmful"]
    assert harmful == {"evil": ["2026-1", [], []], "good": ["2026-2", [], ["6.6.6"]]}
    book = Book("pypi", {"known": {}, "harmful": harmful})
    assert book.about("evil")[0].harmful and book.about("good")[0].versions == ("6.6.6",)


# Examples from the CVSS 3.1 documents (first.org), with their published scores
@pytest.mark.parametrize(
    ("vector", "score", "word"),
    [
        ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H", 10.0, "critical"),
        ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N", 7.5, "high"),
        ("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N", 6.1, "medium"),
        ("CVSS:3.0/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:N/A:N", 3.1, "low"),
        ("CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:C/C:L/I:L/A:N", 6.4, "medium"),
        ("CVSS:3.1/AV:L/AC:L/PR:N/UI:R/S:U/C:H/I:H/A:H", 7.8, "high"),
    ],
)
def test_cvss(vector, score, word):
    assert base_score(vector) == score and level(vector) == word


def test_cvss_that_cannot_be_read():
    assert level("CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N") == ""
    assert level("nonsense") == ""


def test_a_list_that_shrank_is_not_published(tmp_path, monkeypatch, capsys):
    source, out = tmp_path / "from", tmp_path / "out"
    source.mkdir()
    for name, registry in build.REGISTRIES.items():
        with zipfile.ZipFile(source / f"{name}.zip", "w") as packed:
            item = record("GHSA-a", events=[{"introduced": "0"}], registry=registry)
            packed.writestr("a.json", json.dumps(item))
    before = tmp_path / "latest.json"
    before.write_text(json.dumps({"counts": {"pypi": [1, 0]}}), encoding="utf-8")
    line = ["build", "--out", str(out), "--from", str(source), "--before", str(before)]
    monkeypatch.setattr(sys, "argv", line)
    assert build.main() == 0
    about = json.loads((out / "latest.json").read_text(encoding="utf-8"))
    assert about["counts"] == {"pypi": [1, 0], "npm": [1, 0], "maven": [1, 0]}
    before.write_text(json.dumps({"counts": {"pypi": [100, 0]}}), encoding="utf-8")
    assert build.main() == 1
    assert "pypi: 100 entries before, 1 now" in capsys.readouterr().err
