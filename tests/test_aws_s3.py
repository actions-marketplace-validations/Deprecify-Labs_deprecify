"""The AWS SDK for Java S3 recipe on what the fixtures don't show: credentials, regions, and
everything that keeps a file on 1.x as a whole."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from deprecify.migrate import migrate
from deprecify.migrate.recipes.aws_s3 import together

FIXTURES = Path(__file__).parent / "recipes" / "aws-java-sdk-s3-v2"
HEAD = (
    "package app;\n\nimport com.amazonaws.services.s3.AmazonS3;\n"
    "import com.amazonaws.services.s3.AmazonS3ClientBuilder;\n"
)


def _run(tmp_path: Path, body: str, imports: str = ""):
    path = tmp_path / "src" / "main" / "java" / "app" / "A.java"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(HEAD + imports + "\nclass A {\n" + body + "}\n", encoding="utf-8")
    report = migrate(tmp_path, ["aws-java-sdk-s3-v2"])
    return (report.changes[0].after if report.changes else None), [n.message for n in report.notes]


def test_credentials_and_regions(tmp_path):
    after, _ = _run(tmp_path, (
        "    AmazonS3 a = AmazonS3ClientBuilder.standard().withRegion(\"eu-west-1\")\n"
        "            .withCredentials(DefaultAWSCredentialsProviderChain.getInstance()).build();\n"
        "    AmazonS3 b = AmazonS3ClientBuilder.standard().withRegion(Regions.GovCloud)\n"
        "            .withCredentials(new EnvironmentVariableCredentialsProvider()).build();\n"
        "    AmazonS3 c = new AmazonS3Client(new BasicAWSCredentials(\"id\", \"key\"));\n"
    ), "import com.amazonaws.services.s3.AmazonS3Client;\nimport com.amazonaws.regions.Regions;\n"
       "import com.amazonaws.auth.BasicAWSCredentials;\n"
       "import com.amazonaws.auth.DefaultAWSCredentialsProviderChain;\n"
       "import com.amazonaws.auth.EnvironmentVariableCredentialsProvider;\n")  # fmt: skip
    assert '.region(Region.of("eu-west-1"))' in after
    assert ".credentialsProvider(DefaultCredentialsProvider.create())" in after
    assert ".region(Region.US_GOV_WEST_1)" in after
    assert ".credentialsProvider(EnvironmentVariableCredentialsProvider.create())" in after
    assert ("S3Client.builder().region(Region.US_EAST_1).credentialsProvider("
            'StaticCredentialsProvider.create(AwsBasicCredentials.create("id", "key"))).build()'
            ) in after  # 1.x's constructors defaulted to us-east-1  # fmt: skip
    assert "import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;" in after
    assert "com.amazonaws" not in after


@pytest.mark.parametrize(
    ("body", "imports", "why"),
    [
        ("    AmazonS3 s = AmazonS3ClientBuilder.standard().withClientConfiguration(c).build();\n",
         "", "withClientConfiguration"),
        ("    AmazonS3 s = AmazonS3ClientBuilder.standard()\n"
         "        .withRegion(Regions.DEFAULT_REGION).build();\n",
         "import com.amazonaws.regions.Regions;\n", "DEFAULT_REGION"),
        ("    AmazonS3 s = AmazonS3ClientBuilder.defaultClient();\n"
         "    Object r = s.deleteObject(\"b\", \"k\");\n", "", "deleteObject"),
        ("    AmazonS3 s = AmazonS3ClientBuilder.defaultClient();\n"
         "    void f(Object o) { s.putObject(\"b\", \"k\", o); }\n", "", "putObject"),
        ("    AmazonS3 s = AmazonS3ClientBuilder.defaultClient();\n",
         "import com.amazonaws.services.s3.model.*;\n", "model.*"),
        ("    AmazonS3 s = AmazonS3ClientBuilder.defaultClient();\n",
         "import com.amazonaws.services.dynamodbv2.AmazonDynamoDB;\n", "dynamodbv2"),
    ],
)  # fmt: skip
def test_what_keeps_a_file_on_1x(tmp_path, body, imports, why):
    after, notes = _run(tmp_path, body, imports)
    assert after is None  # never half migrated
    assert any(why in note and "no rewrite here yet" in note for note in notes)
    assert any("stays on 1.x as a whole" in note for note in notes)


HANDLER = """package app;

import com.amazonaws.services.s3.model.AmazonS3Exception;

class Handler {
    int f(AmazonS3Exception e) { return e.getStatusCode(); }
}
"""
STAYS = "    AmazonS3 s = AmazonS3ClientBuilder.standard().withClientConfiguration(c).build();\n"
MOVES = "    AmazonS3 s = AmazonS3ClientBuilder.defaultClient();\n"


@pytest.mark.parametrize(("method", "shares"), [
    ("public List<Bucket> all() {", True), ("void show(Bucket one, int n) {", True),
    ("public AmazonS3 client() {", True), ("private List<Bucket> all() {", False),
    ("void f() { try { g(); } catch (Bucket e) {", False),
    ("void f() { for (Bucket b : x) {", False),
    ("public String name(String key) throws IOException {", False),
])  # fmt: skip
def test_which_files_share_the_sdks_types(method, shares):
    imports = "import com.amazonaws.services.s3.model.Bucket;\n"
    assert together._shares(f"{HEAD}{imports}class A {{\n    {method} }}\n}}\n") is shares


@pytest.mark.parametrize(("client", "moves"), [(STAYS, False), (MOVES, True)])
def test_a_file_that_catches_errors_moves_only_with_its_client(tmp_path, client, moves):
    """With the client on 1.x elsewhere, catching 2.x exceptions compiles and misses them all."""
    (tmp_path / "Handler.java").write_text(HANDLER, encoding="utf-8")
    (tmp_path / "B.java").write_text(
        HEAD + "\nclass B {\n" + MOVES + "}\n", encoding="utf-8"
    )  # makes its own client, so it can move by itself
    _run(tmp_path, client)
    report = migrate(tmp_path, ["aws-java-sdk-s3-v2"])
    changed = [change.file for change in report.changes]
    assert "B.java" in changed and ("Handler.java" in changed) is moves
    said = [n.message for n in report.notes if n.file == "Handler.java"]
    assert moves or said == ["Not changed: src/main/java/app/A.java stays on 1.x, and this "
                                "file works with what's there. Move them together"]  # fmt: skip


@pytest.mark.skipif(
    not os.environ.get("DEPRECIFY_DOCKER_TESTS") or not shutil.which("docker"),
    reason="set DEPRECIFY_DOCKER_TESTS=1, with Docker running",
)
def test_the_migrated_fixtures_compile_against_sdk_v2(tmp_path):
    """Maven Central's SDK v2 jars, in the official Maven image."""
    work = tmp_path / "maven"
    shutil.copytree(FIXTURES / "maven-app" / "before", work)
    shutil.copytree(FIXTURES / "maven-app" / "after", work, dirs_exist_ok=True)
    m2 = Path.home() / ".cache" / "deprecify" / "m2"
    m2.mkdir(parents=True, exist_ok=True)
    command = ["docker", "run", "--rm", "-v", f"{work}:/app", "-v", f"{m2}:/root/.m2", "-w", "/app",
               "maven:3.9-eclipse-temurin-21", "mvn", "-q", "-B", "compile"]  # fmt: skip
    result = subprocess.run(
        command, capture_output=True, text=True, timeout=900, encoding="utf-8", errors="replace"
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert (work / "target" / "classes" / "app" / "Store.class").exists()
