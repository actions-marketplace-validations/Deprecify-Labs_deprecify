"""Version order, by each registry's own rules. Maven's pairs come from its documentation and
the tests of its ComparableVersion; npm's from semver.org."""

import pytest

from deprecify.advisories.maven_versions import compare
from deprecify.advisories.versions import early, in_order, key, small_step

MAVEN_SAME = [
    ("1", "1.0"), ("1", "1.0.0"), ("1.0", "1-0"), ("1.0-ga", "1"), ("1.0.final", "1.0"),
    ("1a1", "1-alpha-1"), ("1b2", "1-beta-2"), ("1m3", "1-milestone-3"), ("1cr", "1rc"),
    ("1.0-SNAPSHOT", "1-snapshot"), ("1x", "1-x"), ("2.0.x", "2-x"), ("2.0.0.Final", "2.0"),
    ("1.0.0.RELEASE", "1.0.0"), ("2.0.0.rc", "2-rc"),
]  # fmt: skip
MAVEN_ORDER = [
    ("1", "2"), ("1.5", "2"), ("1.0", "1.1"), ("1.0-alpha-1", "1.0"), ("1.0-alpha-1", "1.0-beta-1"),
    ("1.0-beta-1", "1.0-SNAPSHOT"), ("1.0-SNAPSHOT", "1.0"), ("1.0", "1.0-1"), ("1.0-1", "1.0-2"),
    ("1.0-alpha-1-SNAPSHOT", "1.0-alpha-1"), ("2.0.1", "2.0.1-123"), ("2.0.1-klm", "2.0.1-lmn"),
    ("2.0.1", "2.0.1-xyz"), ("2.0.1-xyz", "2.0.1-123"), ("1.0.0.RC1", "1.0.0-RC2"),
    ("4.0.0.Beta3", "4.0.0-RC1"), ("1-rc", "1"), ("1", "1-sp"), ("2.9.10.7", "2.9.10.8"),
    ("2.9.10", "2.9.10.8"), ("9.4.40.v20210413", "9.4.41.v20210516"), ("2.17.0", "2.17.1"),
    ("31.1-android", "32.0.0-android"), ("5.3.9", "5.3.18"), ("1.0.0-M1", "1.0.0-RC1"),
]  # fmt: skip
NPM_ORDER = [
    "1.0.0-2", "1.0.0-10", "1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta",
    "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0-rc.1", "1.0.0", "1.0.1", "1.10.0", "2.0.0",
]  # fmt: skip


@pytest.mark.parametrize(("left", "right"), MAVEN_SAME)
def test_maven_versions_that_are_the_same(left, right):
    assert compare(left, right) == compare(right, left) == 0


@pytest.mark.parametrize(("older", "newer"), MAVEN_ORDER)
def test_maven_versions_in_order(older, newer):
    assert compare(older, newer) < 0 < compare(newer, older)
    assert key("maven", older) < key("maven", newer)


def test_npm_versions_in_order():
    keys = [key("npm", version) for version in NPM_ORDER]
    assert keys == sorted(keys) and len(set(keys)) == len(keys)
    assert key("npm", "v1.2.3+build.5") == key("npm", "1.2.3")


def test_python_versions_follow_pep_440():
    order = ["1.0.dev1", "1.0a1", "1.0rc1", "1.0", "1.0.post1", "1.1", "1.10", "1!0.5"]
    keys = [key("pypi", version) for version in order]
    assert keys == sorted(keys)


@pytest.mark.parametrize("ecosystem", ["pypi", "npm", "maven"])
def test_a_list_of_versions_is_the_same_every_time(ecosystem):
    """Oldest first, by number and not by letter, whatever order they were found in."""
    order = ["latest", "0.9", "1.9.0", "1.10.0", "2.0"]
    for found in (order, order[::-1], set(order)):
        assert in_order(ecosystem, found) == order
    assert in_order("maven", ["1.0.0", "1.0"]) == in_order("maven", ["1.0", "1.0.0"])


@pytest.mark.parametrize("ecosystem", ["pypi", "npm", "maven"])
@pytest.mark.parametrize("version", ["", "latest", "*", "${spring.version}"])
def test_what_no_registry_reads_is_unknown(ecosystem, version):
    assert key(ecosystem, version) is None


def test_versions_before_a_release():
    assert early("pypi", "2.0rc1") and early("npm", "2.0.0-beta.1") and early("maven", "2.0-M1")
    assert (
        not early("pypi", "2.0") and not early("npm", "2.0.0") and not early("maven", "2.0.RELEASE")
    )


def test_a_small_step_keeps_the_first_number_or_two_before_1_0():
    assert small_step("pypi", "2.31.0", "2.32.4") and small_step("npm", "0.21.1", "0.21.4")
    assert not small_step("npm", "0.21.1", "0.22.0") and not small_step("pypi", "1.26.0", "2.0")
    assert not small_step("maven", "latest", "2.0")
