"""The checks on a project's own code: keys in files, queries built from what a user sends,
certificate checks that are off, and workflows. Every key here is made up while the tests run."""

import json
import shutil
import subprocess

import pytest

from deprecify.assistants.audits import audit_repository
from deprecify.audit import audit
from deprecify.audit.codemap import tree
from deprecify.audit.tracked import tracked
from deprecify.fix.diff import rows
from deprecify.migrate import FileChange
from deprecify.output import audit_html, audit_json, audit_markdown, audit_sarif, audit_text
from deprecify.scanner import scan
from deprecify.ui.snippet import snippet
from deprecify.yourcode import java, javascript, keys, python, workflows
from tests.made_up_keys import KEYS, seen


def lines(look, code, file):
    """(rule, the marked lines it found, the marked lines it should find)"""
    marked = [n for n, text in enumerate(code.split("\n"), 1) if "WRONG" in text]
    return sorted(hit.line for hit in look(code, file)), marked


@pytest.mark.parametrize("name", KEYS)
def test_a_key_of_each_kind_is_found_and_hidden(name):
    code = f'first = 1\nvalue = """{KEYS[name]}"""\nlast = 2\n'
    found = [key for key in keys.find(code) if key.real]
    assert [key.kind.name for key in found] == [name]
    assert code.count("\n", 0, found[0].begins) == (2 if name == "aws" else 1)  # its secret half
    hidden = keys.mask(code)
    assert hidden.count("\n") == code.count("\n") and hidden.endswith("last = 2\n")
    assert not seen(KEYS[name], hidden) and not seen(KEYS[name], found[0].shown)


def test_a_made_up_key_is_hidden_but_no_problem():
    for text in ("AKIA" + "IOSFODNN7EXAMPLE", "ghp_" + "x" * 36, "hf_" + "abcdefgh" * 4 + "ab"):
        assert not [key for key in keys.find(f'key = "{text}"') if key.real]
    wrong_sum = KEYS["github"][:-1] + ("A" if KEYS["github"][-1] != "A" else "B")
    assert not [key for key in keys.find(wrong_sum) if key.real]


def test_a_browsers_google_key_is_meant_to_be_seen():
    page = f'const app = {{ apiKey: "{KEYS["google"]}", authDomain: "a.firebaseapp.com" }};'
    assert not [key for key in keys.find(page) if key.real]


PYTHON = """
import requests, httpx, ssl
from flask import request

@app.route("/user/<name>")
def user(name):
    db.execute(f"SELECT * FROM users WHERE name = '{name}'")  # WRONG
    db.execute("SELECT * FROM users WHERE name = %s", (name,))

@app.route("/page/<int:page>")
def page(page):
    db.execute(f"SELECT * FROM posts LIMIT {page}")

def later():
    query = "SELECT * FROM posts WHERE 1 = 1"
    if request.args.get("q"):
        query += " AND title = '" + request.args["q"] + "'"
    db.execute(query)  # WRONG

def sorted_by():
    column = request.args.get("sort")
    if column not in ("name", "date"):
        column = "name"
    db.execute(f"SELECT * FROM posts ORDER BY {column}")

def inside(name):
    db.execute(f"SELECT * FROM {name}")

requests.get(url, verify=False)  # WRONG
requests.get("https://localhost:8000", verify=False)
context.verify_mode = ssl.CERT_NONE  # WRONG
httpx.get(url, verify=not insecure)

def fetch(url, insecure=False):
    if insecure:
        return httpx.get(url, verify=False)
"""
JAVASCRIPT = """
app.get("/user/:id", async (req, res) => {
  const { id } = req.params;
  await db.query(`SELECT * FROM users WHERE id = '${id}'`); // WRONG
  await db.query("SELECT * FROM users WHERE id = $1", [id]);
  await db.query(`SELECT * FROM users LIMIT ${Number(req.query.n)}`);
  const sort = req.query.sort;
  if (!ALLOWED.includes(sort)) return;
  await db.query(`SELECT * FROM users ORDER BY ${sort}`);
  await sql`SELECT * FROM users WHERE id = ${id}`;
});
const pool = new Pool({ ssl: { rejectUnauthorized: false } }); // WRONG
const local = new Agent({ host: "localhost", rejectUnauthorized: false });
const agent = this.secure ? undefined : new Agent({ rejectUnauthorized: false });
process.env.NODE_TLS_REJECT_UNAUTHORIZED = "0"; // WRONG
"""
JAVA = """class Users {
  void find(HttpServletRequest request) throws Exception {
    String id = request.getParameter("id");
    statement.executeQuery("SELECT * FROM users WHERE id = '" + id + "'"); // WRONG
    connection.prepareStatement("SELECT * FROM users WHERE id = ?");
    int page = Integer.parseInt(request.getParameter("page"));
    statement.executeQuery("SELECT * FROM users LIMIT " + page);
    String own = settings.getParameter("table");
    statement.executeQuery("SELECT * FROM " + own);
  }
  void open(boolean trustAll) {
    if (trustAll) { client.setSSLHostnameVerifier(NoopHostnameVerifier.INSTANCE); }
  }
  void always() {
    client.setSSLHostnameVerifier(NoopHostnameVerifier.INSTANCE); // WRONG
  }
  public void checkServerTrusted(X509Certificate[] chain, String type) { } // WRONG
}
"""


@pytest.mark.parametrize(
    ("look", "code", "file"),
    [(python.look, PYTHON, "a.py"), (javascript.look, JAVASCRIPT, "a.ts"),
     (java.look, JAVA, "A.java")],
)  # fmt: skip
def test_queries_and_certificates(look, code, file):
    found, wanted = lines(look, code, file)
    assert found == wanted


WORKFLOW = """on: [{on}]
jobs:
  greet:
    steps:
      - uses: actions/checkout@v4
      - uses: someone/tool@main
      - uses: someone/tool@v2
      - uses: someone/tool@{commit}
      - uses: us/ours@main
      - run: |
          echo "${{{{ github.event.issue.title }}}}"
          echo "${{{{ github.event.issue.number }}}}"
"""


def test_workflows():
    def found(on, more=""):
        text = WORKFLOW.format(on=on, commit="a" * 40) + more
        return [(hit.rule, hit.line) for hit in workflows.look(text, "w.yml", "us")]

    moving = [("action-branch", 6), ("action-tag", 7)]
    assert found("issues") == [*moving, ("workflow-run", 11)]
    assert found("push") == moving  # nobody else's text comes with a push
    assert found("issues", "    if: github.event.issue.author_association == 'OWNER'\n") == moving
    assert workflows.is_workflow(".github/workflows/a.yml")
    assert not workflows.is_workflow("docs/workflows/a.yml")


@pytest.fixture
def project(tmp_path):
    """A small app that has one of everything, beside tests that do the same on purpose."""
    root = tmp_path / "shop"
    (root / "tests").mkdir(parents=True)
    (root / ".github/workflows").mkdir(parents=True)
    kept = "\n".join(f'{name.upper()} = """{key}"""' for name, key in KEYS.items())
    (root / "keys.py").write_text(kept + "\n", encoding="utf-8")
    asks = f'import openai\n\nopenai.api_key = "{KEYS["openai"]}"\n'
    asks += f'openai.ChatCompletion.create(model="gpt-4", key="{KEYS["openai"]}")\n'
    (root / "app.py").write_text(asks + PYTHON, encoding="utf-8")
    (root / "tests/test_app.py").write_text(PYTHON, encoding="utf-8")
    (root / ".env").write_text(f"KEY={KEYS['groq']}\n", encoding="utf-8")
    flow = WORKFLOW.format(on="issues", commit="a" * 40)
    (root / ".github/workflows/greet.yml").write_text(flow, encoding="utf-8")
    return root


def test_an_audit_has_one_problem_for_each_check_and_file(project):
    found = {p.id: p for p in audit(project, remember=False, offline=True).problems}
    mine = {id: p for id, p in found.items() if p.kind == "code"}
    assert {p.places[0].file for p in mine.values()} == {
        "keys.py", "app.py", ".github/workflows/greet.yml"}  # fmt: skip
    assert len(mine["code:sql:app.py"].places) == 2 and mine["code:sql:app.py"].severity == "high"
    assert mine["code:secret-github:keys.py"].severity == "critical"
    assert "code:secret-groq:keys.py" in mine  # .env isn't in Git, as far as anybody can tell


def test_a_workflow_called_tests_isnt_a_test(project):
    flows = project / ".github/workflows"
    (flows / "greet.yml").rename(flows / "tests.yml")
    found = audit(project, remember=False, offline=True).problems
    assert {p.part for p in found if p.id.startswith("code:workflow")} == {"code"}


def test_a_line_that_somebody_looked_at_is_left_alone(tmp_path):
    code = "import requests\nrequests.get(url, verify=False)  # nosec\n"
    (tmp_path / "app.py").write_text(code, encoding="utf-8")
    assert not audit(tmp_path, remember=False, offline=True).problems


def test_no_key_is_ever_shown(project):
    """In no kind of report, not beside the code, not in a change, and not to an assistant."""
    result = audit(project, remember=False, offline=True)
    shown = [
        audit_text.render(result, show_places=10**9), audit_json.render(result),
        audit_sarif.render(result), audit_markdown.render(result),
        audit_html.render(result, with_code=True),
        json.dumps(audit_repository(str(project), offline=True)),
    ]  # fmt: skip
    for file in ("keys.py", "app.py"):
        text = (project / file).read_text(encoding="utf-8")
        shown += [json.dumps(snippet(project, file, line)) for line in range(1, 40)]
        change = FileChange(file, text, text.replace("import", "import  "), [])
        shown.append(json.dumps(rows(change)))
    for name, key in KEYS.items():
        assert not any(seen(key, text) for text in shown), name


@pytest.mark.parametrize(
    "file, code",
    [
        ("app.py", 'import requests\nrequests.get("%s")\n'),
        ("app.js", 'fetch("%s")\n'),
        ("App.java", 'class App { Object a = java.net.URI.create("%s"); }\n'),
    ],
)
def test_a_key_inside_an_address_is_hidden(tmp_path, file, code):
    """Telegram and Discord put it in the path, and the path is what a scan reports."""
    for address, name, shown in [
        (f"https://api.telegram.org/bot{KEYS['telegram']}/getMe", "telegram", "org/bot…/getMe"),
        (f"https://api.telegram.org/bot{KEYS['telegram'][:-1]}/getMe", "telegram", "org/bot…/"),
        (f"https://api.telegram.org/bot{KEYS['telegram']}abc/getMe", "telegram", "org/bot…/getMe"),
        (KEYS["discord"], "discord", "https://discord…"),
        (KEYS["discord"][:-20], "discord", "https://discord…"),
        (f"https://api.openai.com/v1/{KEYS['stripe']}/x", "stripe", "/v1/sk_live_…/x"),
    ]:
        (tmp_path / file).write_text(code % address, encoding="utf-8")
        report, checked = scan(tmp_path), audit(tmp_path, remember=False, offline=True)
        assert shown in report.apis[0].call_sites[0].symbol
        assert not seen(KEYS[name], json.dumps(report.to_dict()) + audit_json.render(checked))


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
@pytest.mark.parametrize("version", ["2", "4"])
def test_only_files_that_git_has_are_searched(tmp_path, version):
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    (tmp_path / "deep/er").mkdir(parents=True)
    names = ["a.py", "deep/b.py", "deep/er/c file.py", "deep/er/ç.py", ".env.production"]
    for name in names:
        (tmp_path / name).write_text(f'KEY = "{KEYS["groq"]}"\n', encoding="utf-8")
    git("init", "-q")
    git("add", "-A")
    git("update-index", "--index-version", version)
    (tmp_path / ".env").write_text(f'KEY = "{KEYS["groq"]}"\n', encoding="utf-8")
    assert tracked(tmp_path) == set(names)
    assert tracked(tmp_path / "deep") == {"b.py", "er/c file.py", "er/ç.py"}
    found = audit(tmp_path, remember=False, offline=True).problems
    assert {p.places[0].file for p in found} == set(names)


def test_a_broken_index_is_not_trusted(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git/index").write_bytes(b"DIRC\0\0\0\x02\0\0\0\x09cut short")
    assert tracked(tmp_path) is None


def test_the_code_map_is_a_tree_of_lines():
    assert tree({"app/a.py": 10, "app/in/b.py": 5, "c.py": 1}) == {
        "app": {"a.py": 10, "in": {"b.py": 5}}, "c.py": 1}  # fmt: skip
