"""`deprecify migrate`: the engine, manifests, knowledge-base replacements and the command."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from deprecify.cli import app
from deprecify.deprecations import KnowledgeBaseError, load
from deprecify.migrate import apply, migrate, recipe
from deprecify.migrate.manifests import set_requirement

runner = CliRunner()
OLD = "import openai\n\nopenai.Model.list()\n"
ENTRY = """provider = "openai"

[[deprecation]]
id = "test-models"
title = "Test models retire"
kind = "shutdown"
source = "https://example.com/notice"
replacement = "{replacement}"
models = ["old-a", "old-b"]

[deprecation.replacements]
{table}
"""


def _repo(tmp_path: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(text.encode())
    return tmp_path


@pytest.mark.parametrize(
    ("file", "before", "after"),
    [
        ("requirements.txt", "openai==0.28.1\nopenai-whisper==1\n",
         "openai>=1,<2\nopenai-whisper==1\n"),
        ("requirements.txt", "openai  # pinned\n", "openai>=1,<2  # pinned\n"),
        ("reqs.in", "OpenAI[datalib]>=0.27 ; sys_platform != 'win32'\n",
         "OpenAI[datalib]>=1,<2 ; sys_platform != 'win32'\n"),
        ("pyproject.toml", 'dependencies = ["openai>=0.27", "openai_helper==2"]\n',
         'dependencies = ["openai>=1,<2", "openai_helper==2"]\n'),
        ("pyproject.toml", 'openai = { version = "^0.27", optional = true }\n',
         'openai = { version = ">=1,<2", optional = true }\n'),
        ("setup.py", 'install_requires=["openai==0.28"]\n',
         'install_requires=["openai==0.28"]\n'),
    ],
)  # fmt: skip
def test_requirements_move_to_the_recipes_range(file, before, after):
    assert set_requirement(before, file, "openai", ">=1,<2") == after


def test_replacements_must_come_from_the_entrys_own_text(tmp_path):
    def kb(replacement: str, table: str):
        (tmp_path / "x.toml").write_text(
            ENTRY.format(replacement=replacement, table=table), encoding="utf-8"
        )
        return load([tmp_path / "x.toml"])

    loaded = kb("new-a for A; new-b for B.", '"old-a" = "new-a"\n"old-b" = "new-b"')
    assert loaded.final("old-a") == "new-a" and loaded.final("new-a") is None
    assert loaded.final("gpt-4-32k") == "gpt-6-luna"  # gpt-4o is retired too: follow on
    for replacement, table, error in [
        ("new-a.", '"old-a" = "made-up"', "isn't in replacement"),
        ("old-b.", '"old-a" = "old-b"', "must be another model"),
        ("new-a.", '"other" = "new-a"', "unknown keys"),
        ("gpt-4o.", '"old-a" = "gpt-4o"\n"old-b" = "gpt-4o"', None),  # gpt-4o leads on: fine
        ("gpt-4-1106-preview.", '"old-a" = "gpt-4-1106-preview"', "no single replacement"),
    ]:
        if error is None:
            assert kb(replacement, table).final("old-a") == "gpt-6-luna"
            continue
        with pytest.raises(KnowledgeBaseError, match=error):
            kb(replacement, table)


def test_apply_keeps_line_endings_and_writes_nothing_if_a_file_was_edited(tmp_path):
    repo = _repo(tmp_path, {
        "a.py": OLD.replace("\n", "\r\n"),
        "b.py": "﻿" + OLD,
        "c.py": OLD,
        "requirements.txt": "openai==0.28.1\n",
    })  # fmt: skip
    stale = migrate(repo, ["openai-python-v1"])
    (repo / "c.py").write_text(OLD + "# edited meanwhile\n", encoding="utf-8")
    apply(stale)  # c.py would stay on 0.28 with requirements on 1.x: so nothing is written
    assert stale.skipped == ["c.py"] and stale.written == []
    assert (repo / "requirements.txt").read_text(encoding="utf-8") == "openai==0.28.1\n"
    report = apply(migrate(repo, ["openai-python-v1"]))  # run again: all of it
    assert report.skipped == [] and "c.py" in report.written
    assert b"client.models.list()\r\n" in (repo / "a.py").read_bytes()
    assert (repo / "b.py").read_bytes().startswith(b"\xef\xbb\xbf")
    assert (repo / "requirements.txt").read_text(encoding="utf-8") == "openai>=1,<2.34\n"


def test_nothing_happens_where_no_recipe_applies(tmp_path):
    repo = _repo(tmp_path, {
        "app.py": "from openai import OpenAI\nOpenAI().models.list()\n",
        "tests/test_app.py": 'patch("openai.ChatCompletion.create")\nopenai.api_key = "x"\n',
        "broken.py": "import openai\nopenai.Model.list(\n",
    })  # fmt: skip
    report = migrate(repo)
    assert report.changes == [] and report.notes == []  # 1.x code: nothing flags the repo
    with pytest.raises(ValueError, match="no recipe"):
        recipe("nope")


def test_unreadable_python_is_reported_not_changed(tmp_path):
    repo = _repo(tmp_path, {"a.py": OLD, "b.py": "import openai\nopenai.Model.list(\n"})
    report = migrate(repo, ["openai-python-v1"])
    assert [c.file for c in report.changes] == ["a.py"]


def test_openai_error_imports_and_raises(tmp_path):
    source = (
        "import openai.error\nimport openai.error as oe\nfrom openai.error import TryAgain\n"
        "openai.Model.list()\nraise oe.APIError('x')\nraise openai.error.APIConnectionError()\n"
        "r = openai.Completion.create(model='m', prompt='p')\nprint(r['choices'][0].get('text'))\n"
        "print(r.to_dict_recursive())\n"
    )
    report = migrate(_repo(tmp_path, {"a.py": source}), ["openai-python-v1"])
    after = report.changes[0].after
    assert after.startswith("import os\nimport openai\nimport openai as oe\n")
    assert "from openai.error import TryAgain" in after  # no 1.x counterpart: left, and noted
    assert "raise oe.APIError('x', request=None, body=None)" in after
    assert "raise openai.APIConnectionError(request=None)" in after
    assert "print(r.choices[0].text)" in after and "r.model_dump()" in after
    assert any("TryAgain" in note.message for note in report.notes)


def test_slices_of_a_response_are_left_alone(tmp_path):
    """Found in real repositories: `r["choices"][:2]` crashed the recipe."""
    source = (
        "import openai\nr = openai.ChatCompletion.create(model='m', messages=[])\n"
        "first = r['choices'][:2]\nprint(r['choices'][0]['message']['content'][1:])\n"
    )
    after = migrate(_repo(tmp_path, {"a.py": source}), ["openai-python-v1"]).changes[0].after
    assert "first = r.choices[:2]" in after
    assert "print(r.choices[0].message.content[1:])" in after


def test_a_name_that_starts_as_none_still_holds_a_response(tmp_path):
    """Found in a real repository: `result = None`, then `result = response` in a loop."""
    source = (
        "import openai\n\ndef many(n):\n    result = None\n    for _ in range(n):\n"
        "        r = openai.Completion.create(model='m', prompt='p')\n"
        "        if result is None:\n            result = r\n"
        "        else:\n            result['choices'] += r['choices']\n    return result\n"
        "\ndef texts():\n    return [c['text'] for c in many(2)['choices']]\n"
    )
    report = migrate(_repo(tmp_path, {"a.py": source}), ["openai-python-v1"])
    after = report.changes[0].after
    assert "result.choices += r.choices" in after
    # many(2) returns a response, which this recipe can't follow: it says so instead
    assert [(n.line, n.message.split(" reads")[0]) for n in report.notes] == [
        (18, "many(2)['choices']")
    ]
    assert after.splitlines()[17] == "    return [c['text'] for c in many(2)['choices']]"


def test_instructor_patching_moves_to_the_client(tmp_path):
    """Found in a real repository: instructor 0.x's bare patch() patched the 0.x module API."""
    source = (
        "import instructor\nimport openai\n\ninstructor.patch()\n\n"
        "def graph(text):\n"
        "    return openai.ChatCompletion.create(model='m', messages=[], response_model=G)\n"
    )
    report = migrate(_repo(tmp_path, {"a.py": source}), ["openai-python-v1"])
    after = report.changes[0].after
    assert "instructor.patch()" not in after
    assert after.index("client = openai.OpenAI(") < after.index(
        "client = instructor.from_openai(client)"
    )
    assert (
        "return client.chat.completions.create(model='m', messages=[], response_model=G)" in after
    )
    assert any("instructor 1.0" in note.message for note in report.notes)


def test_the_command(tmp_path):
    repo = _repo(tmp_path, {"a.py": OLD, "requirements.txt": "openai==0.28.1\n"})
    listed = runner.invoke(app, ["migrate", "--list"])
    assert "openai-python-v1" in listed.output and "model-ids" in listed.output
    dry = runner.invoke(app, ["migrate", str(repo)])
    assert dry.exit_code == 0 and "+client.models.list()" in dry.output
    assert "2 files would change. Run again with --apply" in dry.output
    assert (repo / "a.py").read_text(encoding="utf-8") == OLD
    data = json.loads(runner.invoke(app, ["migrate", str(repo), "--json"]).output)
    assert [c["file"] for c in data["changes"]] == ["a.py", "requirements.txt"]
    written = runner.invoke(app, ["migrate", str(repo), "--apply", "-r", "openai-python-v1"])
    assert "Wrote 2 files." in written.output and "client.models.list()" in (
        repo / "a.py"
    ).read_text(encoding="utf-8")
    again = runner.invoke(app, ["migrate", str(repo)])
    assert "Nothing to migrate" in again.output
    for args, error in [(["-r", "nope"], "no recipe"), (["-f", "sarif"], "text, json or markdown"),
                        ([str(tmp_path / "missing")], "not a directory")]:  # fmt: skip
        result = runner.invoke(
            app, ["migrate", *(args if "missing" in str(args) else [str(repo), *args])]
        )
        assert result.exit_code == 2 and error in result.output


def test_utf16_requirements_and_pipfiles_move_too(tmp_path):
    """Found in real repositories: PowerShell's UTF-16 `pip freeze`, and Pipfiles."""
    repo = _repo(tmp_path, {"a.py": OLD, "Pipfile": '[packages]\nopenai = "~=0.27"\n'})
    (repo / "requirements.txt").write_bytes("openai==0.28.1\r\nflask\r\n".encode("utf-16"))
    report = apply(migrate(repo, ["openai-python-v1"]))
    assert {"a.py", "Pipfile", "requirements.txt"} <= set(report.written)
    assert (repo / "Pipfile").read_text(encoding="utf-8") == '[packages]\nopenai = ">=1,<2.34"\n'
    raw = (repo / "requirements.txt").read_bytes()
    assert raw.startswith(b"\xff\xfe")  # still UTF-16, little-endian, as it was
    assert raw.decode("utf-16") == "openai>=1,<2.34\r\nflask\r\n"
