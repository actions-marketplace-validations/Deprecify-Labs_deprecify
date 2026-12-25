"""The security list: what an entry covers, which version to move to, and the daily download."""

import json
import urllib.request
from datetime import UTC, datetime, timedelta

import pytest

from deprecify import advisories
from deprecify.advisories import affecting, download, lowest_fix
from deprecify.advisories.data import Advisory
from tests.conftest import known

NOW = datetime(2026, 12, 25, 9, tzinfo=UTC)


def entry(ranges=(), versions=(), id="GHSA-1", harmful=False):
    return Advisory(id, "", "high", "", "", tuple(ranges), tuple(versions), harmful)


@pytest.mark.parametrize(
    ("ranges", "versions", "version", "hit"),
    [
        ([("0", "2.0", "")], (), "1.9.9", True),
        ([("0", "2.0", "")], (), "2.0", False),
        ([("0", "2.0", "")], (), "2.0rc1", True),  # before 2.0
        ([("1.5", "2.0", "")], (), "1.4", False),
        ([("1.5", "", "1.7")], (), "1.7", True),
        ([("1.5", "", "1.7")], (), "1.7.1", False),
        ([("1.5", "", "")], (), "99", True),  # no fix yet
        ([("0", "1.1", ""), ("2.0", "2.3", "")], (), "1.5", False),
        ([("0", "1.1", ""), ("2.0", "2.3", "")], (), "2.2", True),
        ([], ("1.0", "3.0"), "3.0.0", True),  # the same version, written another way
        ([], ("1.0", "3.0"), "3.1", False),
        ([("0", "2.0", "")], (), "unknown", False),
    ],
)
def test_what_an_entry_covers(ranges, versions, version, hit):
    assert bool(affecting([entry(ranges, versions)], "pypi", version)) is hit


def test_a_harmful_package_is_harmful_in_every_version():
    assert affecting([entry(harmful=True)], "npm", "")
    assert affecting([entry(harmful=True)], "npm", "0.0.1-anything")
    one = entry(versions=("4.2.1",), harmful=True)  # one bad upload of a good package
    assert affecting([one], "npm", "4.2.1") and not affecting([one], "npm", "4.2.2")


def test_npms_empty_placeholder_for_a_removed_package_is_not_harmful():
    for version in ("0.0.1-security", "0.0.1-security.0"):
        assert not affecting([entry(harmful=True)], "npm", version)
        assert affecting([entry(harmful=True)], "pypi", version)
    assert affecting([entry(harmful=True)], "npm", "0.0.1")


def test_the_version_to_move_to_has_no_other_known_problem():
    about = [entry([("0", "1.2", "")]), entry([("1.2", "1.4", "")], id="GHSA-2")]
    assert lowest_fix(about, "pypi", "1.0") == ("1.4", [])
    assert lowest_fix(about, "pypi", "1.3") == ("1.4", [])


def test_no_early_version_unless_one_is_in_use():
    about = [entry([("0", "2.0rc1", "")]), entry([("0", "2.0", "")], id="GHSA-2")]
    assert lowest_fix(about, "pypi", "1.0") == ("2.0", [])
    assert lowest_fix(about[:1], "pypi", "2.0b1") == ("2.0rc1", [])


def test_the_version_that_fixes_most_when_none_fixes_all():
    stays = entry([("0", "", "")], id="GHSA-3")
    about = [entry([("0", "1.2", "")]), entry([("0", "1.4", "")], id="GHSA-2"), stays]
    assert lowest_fix(about, "pypi", "1.0") == ("1.4", [stays])
    assert lowest_fix([stays], "pypi", "1.0") == ("", [stays])


def test_download_once_a_day(security_list, data_folder):
    folder = security_list(NOW, pypi={"known": {"thing": [known("thing")]}})
    first = advisories.get(now=NOW)
    assert first.made == NOW and first.note == ""
    assert first.counts["pypi"] == [1, 0]
    assert first.book("pypi").about("thing")[0].url.endswith("/GHSA-1111")

    security_list(NOW + timedelta(days=1))  # another folder: not looked at before tomorrow
    assert advisories.get(now=NOW + timedelta(hours=5)).counts["pypi"] == [1, 0]
    assert advisories.get(now=NOW + timedelta(hours=21)).counts["pypi"] == [0, 0]
    assert len(list((data_folder / "advisories").glob("*.zip"))) == 1  # the old one is gone
    assert folder.exists()


def test_offline_uses_the_list_from_before_and_says_how_old_it_is(security_list, monkeypatch):
    security_list(NOW, pypi={"known": {"thing": [known("thing")]}})
    advisories.get(now=NOW)
    monkeypatch.setenv("DEPRECIFY_ADVISORIES", "/nowhere")
    later = NOW + timedelta(days=5)
    offline = advisories.get(offline=True, now=later)
    assert offline.counts["pypi"] == [1, 0] and offline.note == ""
    assert offline.age(later) == 5
    failed = advisories.get(now=later)
    assert failed.counts["pypi"] == [1, 0]
    assert failed.note.startswith("Today's security list couldn't be downloaded: ")


def test_no_list_at_all():
    nothing = advisories.get(offline=True)
    assert nothing.made is None and "no security list" in nothing.note


@pytest.mark.parametrize(
    ("change", "said"),
    [
        ({"sha256": "0" * 64}, "checksum"),
        ({"format": 99}, "newer Deprecify"),
        ({"file": "../../elsewhere.zip"}, "isn't a security list"),
        ({"sha256": "short"}, "isn't a security list"),
    ],
)
def test_a_list_that_is_not_right_never_replaces_a_good_one(security_list, change, said):
    security_list(NOW, pypi={"known": {"thing": [known("thing")]}})
    advisories.get(now=NOW)
    bad = security_list(NOW + timedelta(days=1)) / "latest.json"
    about = json.loads(bad.read_text(encoding="utf-8"))
    bad.write_text(json.dumps(about | change), encoding="utf-8")
    kept = advisories.get(now=NOW + timedelta(days=1))
    assert said in kept.note and kept.counts["pypi"] == [1, 0] and kept.made == NOW


def test_a_broken_file_on_this_computer_is_downloaded_again(security_list, data_folder):
    security_list(NOW)
    advisories.get(now=NOW)
    next((data_folder / "advisories").glob("*.zip")).write_bytes(b"half a fi")
    assert advisories.get(now=NOW).made == NOW
    next((data_folder / "advisories").glob("*.zip")).write_bytes(b"half a fi")
    assert advisories.get(now=NOW, offline=True).made is None


def test_the_download_sends_nothing_about_you(security_list, monkeypatch):
    """Two requests, the same for everybody: two public addresses and a plain program name."""
    folder, asked = security_list(NOW), []

    class Answer:
        def __init__(self, request):
            self.url = request.full_url
            self.body = (folder / self.url.rpartition("/")[2]).read_bytes()

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self, most):
            return self.body[:most]

    def urlopen(request, timeout):
        asked.append((request.full_url, dict(request.header_items()), request.data))
        return Answer(request)

    monkeypatch.delenv("DEPRECIFY_ADVISORIES")
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    assert advisories.get(now=NOW).note == ""
    name = json.loads((folder / "latest.json").read_text(encoding="utf-8"))["file"]
    assert asked == [
        (f"{download.HOME}/{file}", {"User-agent": "deprecify"}, None)
        for file in ("latest.json", name)
    ]


def test_only_https(monkeypatch, security_list):
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: pytest.fail("not over http"))
    monkeypatch.setenv("DEPRECIFY_ADVISORIES", "http://example.com/list")
    assert advisories.get(now=NOW).made is None
