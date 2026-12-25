"""Licences: the names people write, what each asks, and the notices file."""

import pytest

from deprecify.licences import AUDIENCES, RESULTS, Rules, from_python, judge, kind, proper
from deprecify.licences.kinds import kinds
from deprecify.licences.notices import notices
from deprecify.licences.texts import by_text, one
from deprecify.packages.model import Package

MIT = """MIT License. Copyright (c) 2026 Somebody
Permission is hereby granted, free of charge, to any person obtaining a copy of this software"""
BSD3 = """Redistribution and use in source and binary forms, with or without modification...
Neither the name of the author nor the names of its contributors may be used"""
GPL3 = "GNU GENERAL PUBLIC LICENSE\n  Version 3, 29 June 2007 ... GNU Affero General Public License"


@pytest.mark.parametrize(
    ("said", "name"),
    [
        ("The MIT License (MIT)", "MIT"),
        ("Apache License, Version 2.0", "Apache-2.0"),
        ("Apache Software License v2", "Apache-2.0"),
        ("Eclipse Public License - v 1.0", "EPL-1.0"),
        ("GPL-2.0-with-classpath-exception", "GPL-2.0 WITH Classpath-exception-2.0"),
        ("CDDL + GPLv2 with classpath exception",
         "CDDL-1.1 OR GPL-2.0 WITH Classpath-exception-2.0"),
        ("Server Side Public License (SSPL) version 1", "SSPL-1.0"),
        ("(MIT OR Apache-2.0)", "MIT OR Apache-2.0"),
        ("MIT or Apache 2.0", "MIT OR Apache-2.0"),
        ("mit/apache-2.0", "MIT OR Apache-2.0"),
        ("LGPL-3.0-or-later", "LGPL-3.0-or-later"),
        ("https://opensource.org/licenses/MIT", "MIT"),
        ("FSL-1.1-MIT", "FSL-1.1-MIT"),  # not in our list, and still what the package says
        (MIT + " and more words" * 20, "MIT"),
        ("SEE LICENSE IN LICENSE", ""),
        ("ask me", ""),
        ("", ""),
    ],
)  # fmt: skip
def test_the_proper_name(said, name):
    assert proper(said) == name


def test_a_python_package_says_it_in_three_places():
    bsd = ["License :: OSI Approved :: BSD License"]
    assert from_python("MIT", "BSD", bsd) == "MIT"
    assert from_python("", "BSD-3-Clause", bsd) == "BSD-3-Clause"
    assert from_python("", "", bsd) == "BSD"
    assert from_python("", "ask me", ["Programming Language :: Python"]) == ""


def test_a_licence_file_counts_only_when_it_holds_one_licence():
    assert (by_text(MIT), by_text(BSD3), by_text(GPL3)) == ("MIT", "BSD-3-Clause", "GPL-3.0")
    assert by_text(MIT + "\nCommons Clause: you may not sell it") == ""
    assert by_text(MIT + BSD3) == ""
    assert (one([MIT, MIT + "."]), one([MIT, BSD3]), one([])) == ("MIT", "", "")


def test_every_kind_says_what_it_asks_of_every_audience():
    seen = set()
    for one_kind in kinds().values():
        assert set(one_kind.must) == set(one_kind.result) == set(AUDIENCES), one_kind.id
        assert set(one_kind.result.values()) <= set(RESULTS)
        assert not seen & set(one_kind.ids)
        seen |= set(one_kind.ids)


@pytest.mark.parametrize(
    ("licence", "team", "website", "install"),
    [
        ("MIT", "allowed", "allowed", "allowed"),
        ("GPL-3.0", "allowed", "allowed", "conflict"),
        ("AGPL-3.0", "look", "conflict", "conflict"),
        ("GPL-2.0 WITH Classpath-exception-2.0", *[kind("LGPL-3.0").result[a] for a in AUDIENCES]),
        ("MIT OR GPL-3.0", "allowed", "allowed", "allowed"),  # you choose
        ("MIT AND AGPL-3.0", "look", "conflict", "conflict"),  # both apply
        ("Something-9.9", "look", "look", "look"),
        ("Unknown", "look", "look", "look"),
    ],
)
def test_the_result_depends_on_who_uses_the_app(licence, team, website, install):
    said = [judge(licence, Rules(audience))[0] for audience in AUDIENCES]
    assert said == [team, website, install]


def test_code_for_browsers_is_given_out_and_tools_are_not():
    rules = Rules("website")
    assert judge("GPL-3.0", rules, ecosystem="npm")[0] == "look"
    assert judge("GPL-3.0", rules, ecosystem="pypi")[0] == "allowed"
    assert judge("AGPL-3.0", rules, dev=True)[0] == "allowed"


def test_the_projects_own_rule_wins():
    rules = Rules("install", True, {"MIT": "block", "GPL-3.0": "allow", "MPL-2.0": "review"})
    assert judge("MIT", rules) == ("conflict", "MIT")
    assert judge("MIT", rules, dev=True)[0] == "conflict"
    assert judge("GPL-3.0-or-later", rules)[0] == "allowed"
    assert judge("MPL-2.0", rules)[0] == "look"
    assert judge("MIT OR Apache-2.0", rules) == ("allowed", "Apache-2.0")


def test_notices_have_one_kind_of_line_ending(tmp_path):
    """A package made on Windows ends its lines in \\r\\n. Mixed with ours, the file had both, and
    on Windows an empty line after each. The same text with other endings is the same text."""
    (tmp_path / "LICENSE").write_bytes(MIT.replace("\n", "\r\n").encode())
    (tmp_path / "LICENSE.txt").write_bytes(MIT.encode())
    said = notices("shop", [(Package("npm", "left", "1.0.0", "x"), "MIT", tmp_path)])
    assert "\r" not in said and said.count(MIT) == 1


def test_the_notices_file(tmp_path):
    (tmp_path / "LICENSE").write_text(MIT, encoding="utf-8")
    (tmp_path / "licenses").mkdir()
    (tmp_path / "licenses" / "LICENSE.txt").write_text(BSD3, encoding="utf-8")
    here, gone = Package("npm", "left", "1.0.0", "x"), Package("maven", "org.x:y", "2.0", "x")
    said = notices("shop", [(here, "MIT", tmp_path), (gone, "Apache-2.0", None)])
    assert said.startswith("Third-party notices for shop\n\nThis app uses 2 packages")
    assert MIT in said and BSD3 in said and "For 1 of them" in said
    assert "https://www.npmjs.com/package/left/v/1.0.0" in said
    assert "https://central.sonatype.com/artifact/org.x/y/2.0" in said
    assert "not legal advice" in said
    assert "For " not in notices("shop", [(here, "MIT", tmp_path)]).partition("-----")[0]
