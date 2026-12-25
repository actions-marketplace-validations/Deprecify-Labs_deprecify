"""AWS SDK for Java 1.x -> 2.x, for S3: the client, common calls, exceptions, dependencies.

A file is moved as a whole or not at all: anything 1.x in it without a rewrite here keeps it
on 1.x, with a note saying what. AWS's migration tool covers more of the SDK; this recipe
also covers the client constructors it leaves, and its changes are checked by your tests.
"""

from __future__ import annotations

import re

from deprecify.migrate.model import Note
from deprecify.migrate.recipes.aws_s3 import calls, clients, imports, together
from deprecify.migrate.recipes.aws_s3 import names as n
from deprecify.migrate.recipes.aws_s3.plan import Plan
from deprecify.migrate.recipes.treeedits import TreeRecipe, descendants, line, text
from deprecify.scanner.java import JAVA

POM = re.compile(r"<dependency>(?:(?!</dependency>).)*?<artifactId>aws-java-sdk-s3</artifactId>"
                 r"(?:(?!</dependency>).)*?</dependency>", re.S)  # fmt: skip
GRADLE = re.compile(r"""(['"])com\.amazonaws:aws-java-sdk-s3(?::[^'"]*)?\1""")
KEEP = "aws-java-sdk-s3 stays alongside: some files still use 1.x S3. Remove it once none do"


def _called(node) -> str:
    """The method a call names, or the class a `new` makes."""
    field = {"method_invocation": "name", "object_creation_expression": "type"}.get(node.type)
    return text(node.child_by_field_name(field)) if field else ""


class AwsS3V2(TreeRecipe):
    id = "aws-java-sdk-s3-v2"
    title = "AWS SDK for Java 1.x to 2.x, for S3: the client, common calls and exceptions"
    entries = ("aws-sdk-java-v1-end-of-support",)
    suffixes = (".java",)

    def language(self, file):
        return JAVA

    def edits(self, root, file, sites, kb):
        by_line: dict[int, list[str]] = {}
        for site in sites:
            by_line.setdefault(site.line, []).append(site.symbol)
        plan = Plan(file, self.id, by_line)
        found = imports.read(root, plan)
        if not plan.local:  # no 1.x S3 here (another service, say): only what it can't do
            return [], plan.failed
        clients.rewrite(root, plan)
        calls.rewrite(root, plan)
        imports.rename(root, plan)
        for node in descendants(root):  # every 1.x call the scan found must be handled
            called = _called(node)
            if called and not plan.overlaps(node) and any(
                s.startswith(("com.amazonaws", "new com.amazonaws"))
                and s.rsplit(".", 1)[-1] == called
                for s in by_line.get(line(node), ())
            ):  # fmt: skip
                plan.fail(node, n.UNSUPPORTED.format(code=" ".join(text(node).split())))
        if plan.failed:
            return [], [*plan.failed, Note(file, plan.failed[0].line, self.id, n.WHOLE_NOTE)]
        imports.finish(root, found, plan)
        return plan.edits, plan.notes

    def settle(self, done):
        return together.settle(done, self.id)

    def manifest_edit(self, text, file, used):
        keep = used("com.amazonaws.services.s3")
        if file.endswith("pom.xml") and (match := POM.search(text)):
            block = match.group(0)  # the same block, its values swapped: the layout stays
            body = block.replace("<groupId>com.amazonaws</groupId>", f"<groupId>{n.V2}</groupId>")
            body = body.replace(
                "<artifactId>aws-java-sdk-s3</artifactId>", "<artifactId>s3</artifactId>"
            )
            version = f"<version>{n.VERSION}</version>"
            if "<version>" in body:
                body = re.sub(r"<version>[^<]*</version>", version, body, count=1)
            else:  # versions from a BOM: 2.x needs its own
                body = re.sub(r"(\s*)(<artifactId>s3</artifactId>)", rf"\1\2\1{version}", body)
            indent = text[text.rfind("\n", 0, match.start()) + 1 : match.start()]
            new = f"{block}\n{indent}{body}" if keep else body
        elif file.endswith((".gradle", ".gradle.kts")) and (match := GRADLE.search(text)):
            quote = match.group(1)
            body = f"{quote}{n.V2}:s3:{n.VERSION}{quote}"
            whole = text[text.rfind("\n", 0, match.start()) + 1 : text.find("\n", match.end())]
            if keep:
                return text.replace(whole, f"{whole}\n{whole.replace(match.group(0), body)}", 1), [
                    Note(file, 1, self.id, KEEP)
                ]
            return text.replace(match.group(0), body, 1), []
        else:
            return text, []
        return text.replace(block, new, 1), [Note(file, 1, self.id, KEEP)] * keep
