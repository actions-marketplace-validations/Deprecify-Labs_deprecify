"""What an audit says about what a project is built on: old packages and licences, the rows for
the chart, and the choices in deprecify.toml."""

import json

import pytest
from typer.testing import CliRunner

from deprecify.audit import audit, to_dict
from deprecify.audit.choices import parse
from deprecify.audit.choices_edit import with_licences
from deprecify.audit.outdated import step
from deprecify.cli import app
from deprecify.licences import Rules

runner = CliRunner()
LOCK = {
    "lockfileVersion": 3,
    "packages": {
        "": {"dependencies": {"left": "^1", "chart": "^1"}, "devDependencies": {"tool": "^1"}},
        "node_modules/left": {"version": "1.0.0", "license": "MIT",
                              "dependencies": {"deep": "*"}},
        "node_modules/chart": {"version": "1.4.0", "license": "AGPL-3.0"},
        "node_modules/deep": {"version": "0.1.0", "license": "Odd-1.0"},
        "node_modules/tool": {"version": "1.0.0", "license": "AGPL-3.0", "dev": True},
    },
}  # fmt: skip


@pytest.fixture
def shop(tmp_path, registry):
    page = {"licence": "MIT", "files": {"index.js": "exports.run = 1"}}
    registry(npm={"left": {"1.0.0": page, "3.0.0": {"licence": "MIT", "files": {"i.js": ""}}},
                  "chart": {"1.4.0": page, "1.5.0": page}, "tool": {"1.0.0": page, "9.0.0": page},
                  "deep": {"0.1.0": page, "8.0.0": page}})  # fmt: skip
    top = LOCK["packages"][""]
    (tmp_path / "package.json").write_text(json.dumps(top), encoding="utf-8")
    (tmp_path / "package-lock.json").write_text(json.dumps(LOCK, indent=1), encoding="utf-8")
    code = 'import { run } from "left"\nimport c from "chart"\n'
    (tmp_path / "app.js").write_text(code, encoding="utf-8")
    return tmp_path


def problems(root):
    return {p.id: p for p in audit(root, remember=False).problems}


def test_only_packages_you_chose_that_are_far_behind(shop):
    found = problems(shop)
    assert [id for id in found if id.startswith("outdated:")] == ["outdated:npm:left"]
    left = found["outdated:npm:left"]
    assert (left.severity, left.title, left.when) == ("low", "left is far behind", "Far behind")
    assert left.why.startswith("You have 1.0.0, and the newest is 3.0.0, 2 main versions on.")
    assert left.upgrade == {"1.0.0": "3.0.0"} and left.breaks is None and left.breakable
    assert [p.file for p in left.places] == ["app.js", "package-lock.json"]


@pytest.mark.parametrize(
    ("have", "newest", "said"),
    [("1.0", "1.0", "new"), ("1.0", "1.9", "behind"), ("1.9", "2.0", "far"), ("2.0", "1.0", "new"),
     ("0.1.0", "0.2.0", "far"), ("0.1.0", "0.1.9", "behind"), ("what", "2.0", "")],
)  # fmt: skip
def test_how_far_behind(have, newest, said):
    assert step("pypi", have, newest) == said


def test_licences_as_problems(shop):
    found = problems(shop)
    asks = found["licence:AGPL-3.0"]
    assert (asks.severity, asks.when, asks.title) == \
           ("high", "Conflict", "1 package has the licence AGPL-3.0")  # fmt: skip
    assert "chart" in asks.details["Packages"] and "tool" not in asks.details["Packages"]
    assert "not legal advice" in asks.fix
    odd = found["licence:Odd-1.0"]
    assert (odd.severity, odd.details["Brought in by"]) == ("low", "left")


def test_choices_about_licences(shop):
    (shop / "deprecify.toml").write_text(
        '[licences]\naudience = "team"\nallow = ["Odd-1.0"]\nblock = ["MIT"]\n', encoding="utf-8"
    )
    found = problems(shop)
    assert found["licence:AGPL-3.0"].when == "Needs a look" and "licence:Odd-1.0" not in found
    assert found["licence:MIT"].why == "Your own rule says to block it."


@pytest.mark.parametrize(
    "text",
    ['[licences]\naudience = "me"', '[licences]\nallow = "MIT"', "licences = 1"],
)
def test_choices_that_make_no_sense_are_said(text):
    with pytest.raises(ValueError):
        parse(text)


def test_changing_the_choices_keeps_the_rest_of_the_file():
    text = '# ours\nskip = ["old"]\n\n[licences]\n# asked the lawyer\naudience = "team"\n\n' \
           '[[ignore]]\nproblem = "x"\n'  # fmt: skip
    said = with_licences(text, Rules("install", True, {"MPL-2.0": "allow", "MIT": "allow"}))
    assert said == '# ours\nskip = ["old"]\n\n[licences]\n# asked the lawyer\n' \
                   'audience = "install"\nallow = ["MIT", "MPL-2.0"]\n\n[[ignore]]\n' \
                   'problem = "x"\n'  # fmt: skip
    assert parse(said).licences == Rules("install", True, {"MIT": "allow", "MPL-2.0": "allow"})
    assert with_licences("", Rules()) == ""
    fresh = with_licences('skip = ["a"]\n', Rules("team", True))
    assert fresh == 'skip = ["a"]\n\n[licences]\naudience = "team"\n'
    assert with_licences(fresh, Rules()).strip() == 'skip = ["a"]'


def test_one_row_for_each_package(shop):
    data = to_dict(audit(shop, remember=False))
    rows = {row["name"]: row for row in data["packages"]}
    assert list(rows)[:2] == ["chart", "left"] and set(rows) == {"left", "chart", "tool", "deep"}
    left = rows["left"]
    assert (left["health"], left["files"], left["newest"], left["direct"]) == \
           ("far", 1, "3.0.0", True)  # fmt: skip
    assert [data["packages"][i]["name"] for i in left["needs"]] == ["deep"]
    assert rows["chart"]["health"] == "licence" and rows["chart"]["result"] == "conflict"
    assert rows["tool"]["dev"] and rows["tool"]["result"] == "allowed"
    assert "newest" not in rows["deep"] and not rows["deep"]["direct"]
    table = data["licences"]
    assert (table["audience"], table["chosen"]) == ("website", False)
    assert set(table["asks"]) == {"MIT", "AGPL-3.0", "Odd-1.0"}
    assert table["asks"]["AGPL-3.0"]["result"] == "conflict"


def test_offline_says_what_it_did_not_look_up(shop, asked):
    asked.clear()
    result = audit(shop, remember=False, offline=True)
    assert asked == [] and result.checked == ("shutdown", "code")
    said = runner.invoke(app, ["audit", str(shop), "--offline"]).output
    assert "Newest versions and licences weren't looked up." in said


def test_the_notices_command(shop, tmp_path_factory):
    out = tmp_path_factory.mktemp("out") / "NOTICES.txt"
    said = runner.invoke(app, ["notices", str(shop), "-o", str(out)])
    assert said.exit_code == 0, said.output
    text = out.read_text(encoding="utf-8")
    assert "This app uses 3 packages" in text and "Licence: AGPL-3.0" in text
    assert "tool 1.0.0" not in text  # only its developers use it
    assert runner.invoke(app, ["notices", str(shop / "nowhere")]).exit_code != 0
