"""What is asked of PyPI, npm and Maven Central, and what is kept from one scan to the next."""

import json
from datetime import date

import pytest

from deprecify.packages.model import Inventory, Package
from deprecify.registry import look_up, web
from deprecify.registry.contents import contents
from deprecify.registry.inside import Inside
from deprecify.registry.installed import Installed

TODAY = date(2026, 12, 25)
MIT = "Permission is hereby granted, free of charge, to any person obtaining a copy of this"


def stock(*packages, own=()):
    return Inventory(
        [Package(*p[:3], file="lock", direct=len(p) < 4) for p in packages], own=set(own)
    )


def look(root, inventory, **options):
    return look_up(root, inventory, today=TODAY, **options)


def test_licences_needs_and_newest_versions(tmp_path, registry, asked):
    registry(
        pypi={"web": {"1.0": {"licence": "MIT", "needs": ["Parser>=1", "x; extra == 'y'"]},
                      "2.0": {"licence": "Apache-2.0"}}},
        npm={"@a/left": {"1.0.0": {"licence": "ISC", "needs": {"right": "^1"}}}},
        maven={"org.x:top": {"1": {"licence": "EPL 2.0"}},
               "org.x:y": {"1.0": {"parent": "org.x:top:1"}, "1.1": {}, "2.0-beta1": {}}},
    )  # fmt: skip
    named = [("pypi", "web", "1.0"), ("npm", "@a/left", "1.0.0"), ("maven", "org.x:y", "1.0")]
    packages = stock(*named, ("npm", "gone", "9.9.9", "brought in"))
    facts = look(tmp_path, packages)
    web_kit = facts.about["pypi", "web", "1.0"]
    assert (web_kit.licence, web_kit.requires, web_kit.optional) == ("MIT", ("parser",), ("x",))
    assert facts.about["npm", "@a/left", "1.0.0"].requires == ("right",)
    assert facts.about["maven", "org.x:y", "1.0"].licence == "EPL-2.0"  # its parent says so
    assert facts.newest == {("pypi", "web"): "2.0", ("npm", "@a/left"): "1.0.0",
                            ("maven", "org.x:y"): "1.1"}  # fmt: skip
    assert facts.missing == {("npm", "gone", "9.9.9")} and facts.note == ""

    asked.clear()
    assert look(tmp_path, packages) == facts and asked == []  # nothing is asked twice in a day
    look_up(tmp_path, packages, today=date(2026, 12, 26))
    assert ("pypi.org", "/pypi/web/json") in asked and len(asked) < 6  # only the newest versions


def test_private_packages_and_your_own_are_never_named(tmp_path, registry, asked):
    registry()
    packages = stock(("npm", "@acme/secret", "1.0.0"), ("pypi", "mine", "1.0"),
                     own=[("pypi", "mine")])  # fmt: skip
    packages.packages[0].public = False
    facts = look(tmp_path, packages)
    assert asked == [] and facts.note == "" and not facts.about


def test_the_licence_file_is_read_when_the_page_names_none(tmp_path, registry):
    registry(
        pypi={"web": {"1.0": {"files": {"web-1.0.dist-info/licenses/LICENSE": MIT}}}},
        npm={"left": {"1.0.0": {"files": {"LICENSE.md": MIT}}},
             "odd": {"1.0.0": {"files": {"LICENSE": "do what I say"}}}},
    )  # fmt: skip
    facts = look(tmp_path, stock(("pypi", "web", "1.0"), ("npm", "left", "1.0.0"),
                                 ("npm", "odd", "1.0.0")))  # fmt: skip
    assert facts.about["pypi", "web", "1.0"].licence == "MIT"
    assert facts.about["npm", "left", "1.0.0"].licence == "MIT"
    assert facts.about["npm", "odd", "1.0.0"].licence == "Unknown"


def test_without_the_internet_what_is_known_is_used(tmp_path, registry, asked, monkeypatch):
    many = [("npm", f"p{i}", "1.0.0") for i in range(40)]
    registry(npm={name: {"1.0.0": {"licence": "MIT"}} for _, name, _ in many[:1]})
    look(tmp_path, stock(many[0]))
    asked.clear()

    def away(*_):
        asked.append("asked")
        raise OSError("no internet")

    monkeypatch.setattr(web, "_ask", away)
    facts = look(tmp_path, stock(*many))
    assert facts.about["npm", "p0", "1.0.0"].licence == "MIT"
    assert "couldn't be looked up: the internet didn't answer" in facts.note
    assert len(asked) < 40  # it gives up soon, and doesn't try 78 times
    asked.clear()
    offline = look(tmp_path, stock(*many), offline=True)
    assert offline.newest == {("npm", "p0"): "1.0.0"} and asked == [] and offline.note == ""


def test_when_time_is_up_the_rest_waits(tmp_path, registry):
    registry(npm={"left": {"1.0.0": {"licence": "MIT"}}})
    facts = look(tmp_path, stock(("npm", "left", "1.0.0")), seconds=-1)
    assert facts.note.startswith("2 packages couldn't be looked up: time was up.")
    assert look(tmp_path, stock(("npm", "left", "1.0.0"))).note == ""


def test_what_is_installed_here_needs_no_question(tmp_path, registry, asked):
    registry()
    inside = tmp_path / "node_modules" / "left"
    inside.mkdir(parents=True)
    page = {"name": "left", "version": "1.0.0", "license": "MIT", "dependencies": {"right": "1"}}
    (inside / "package.json").write_text(json.dumps(page), encoding="utf-8")
    info = tmp_path / ".venv" / "lib" / "python3.12" / "site-packages" / "Web_Kit-1.0.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text("Name: Web-Kit\nRequires-Dist: parser\n", encoding="utf-8")
    (info / "LICENSE").write_text(MIT, encoding="utf-8")
    packages = [Package("npm", "left", "1.0.0", "package-lock.json"),
                Package("pypi", "web-kit", "1.0", "uv.lock")]  # fmt: skip
    local = Installed(tmp_path)
    assert (local.about(packages[0]).licence, local.about(packages[0]).requires) == \
           ("MIT", ("right",))  # fmt: skip
    assert (local.about(packages[1]).licence, local.about(packages[1]).requires) == \
           ("MIT", ("parser",))  # fmt: skip
    facts = look(tmp_path, Inventory(packages))
    assert len(facts.about) == 2 and asked == []  # neither was chosen: their newest isn't asked


def test_what_a_package_puts_on_a_computer(registry, asked):
    points = "[console_scripts]\nserve = a:b\n[pytest11]\nx = y\n"
    registry(
        pypi={"soup": {"4": {"files": {"bs4/__init__.py": "", "bs4/x/__init__.py": "",
                                       "google/soup/__init__.py": "", "one.py": "",
                                       "soup-4.dist-info/entry_points.txt": points}}},
              "source-only": {"1": {}}},
        npm={"@a/tool": {"1.0.0": {"bin": "cli.js"}}},
    )  # fmt: skip
    found = contents(web.get, "pypi", "soup", "4")
    assert found.modules == ("bs4", "google.soup", "one") and found.commands == ("serve",)
    assert found.plugin
    assert contents(web.get, "pypi", "source-only", "1") is None
    assert contents(web.get, "npm", "@a/tool", "1.0.0").commands == ("tool",)

    inside = Inside(web.get, TODAY)
    assert inside("pypi", "soup", "4") == found and inside("pypi", "source-only", "1") is None
    inside.save()
    asked.clear()
    again = Inside(web.get, TODAY)
    assert again("pypi", "soup", "4") == found and again("pypi", "source-only", "1") is None
    assert asked == []


def test_only_the_four_registries_are_ever_asked():
    with pytest.raises(ValueError):
        web.get("example.com", "/")
