from deprecify.migrate import migrate
from deprecify.output.pr_text import render_pr


def test_a_model_id_pull_request_says_why(tmp_path):
    # model-ids fixes any retired model rather than a fixed list of entries, so its pull
    # request still cites the provider's notice
    (tmp_path / "app.py").write_text(
        'import openai\n\nclient = openai.OpenAI()\nclient.responses.create(model="gpt-4o")\n',
        encoding="utf-8",
    )
    body = render_pr(migrate(tmp_path, ["model-ids"]))
    assert "### Why" in body
    assert "GPT-4o" in body
    assert "https://developers.openai.com/api/docs/deprecations" in body


def test_why_leaves_out_what_the_change_did_not_touch(tmp_path):
    (tmp_path / "app.py").write_text('MODEL = "gpt-4o"\n', encoding="utf-8")
    (tmp_path / "old.py").write_text("import openai\nopenai.ChatCompletion.create()\n",
                                     encoding="utf-8")  # fmt: skip
    body = render_pr(migrate(tmp_path, ["model-ids"]))
    assert "GPT-4o" in body
    assert "openai.ChatCompletion" not in body.split("### Changes")[0]
