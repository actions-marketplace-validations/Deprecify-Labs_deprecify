"""The recipes, in the order they run. The line-based one goes first, before any rewrite
moves lines."""

from __future__ import annotations

from deprecify.migrate.recipe import Recipe
from deprecify.migrate.recipes.aws_s3 import AwsS3V2
from deprecify.migrate.recipes.huggingface_settings import HuggingFaceRepoSettings
from deprecify.migrate.recipes.langchain_classic import LangChainClassic
from deprecify.migrate.recipes.model_ids import ModelIds
from deprecify.migrate.recipes.openai_node import OpenAINodeV4
from deprecify.migrate.recipes.openai_v1 import OpenAIv1
from deprecify.migrate.recipes.pinecone_v3 import PineconeV3
from deprecify.migrate.recipes.slack_upload import SlackUploadV2

RECIPES: tuple[Recipe, ...] = (
    ModelIds(),
    OpenAIv1(),
    OpenAINodeV4(),
    LangChainClassic(),
    PineconeV3(),
    SlackUploadV2(),
    HuggingFaceRepoSettings(),
    AwsS3V2(),
)


def recipe(name: str, extra=()) -> Recipe:
    for item in (*extra, *RECIPES):  # one that was passed in goes before the built-in one
        if item.id == name:
            return item
    raise ValueError(
        f"no recipe {name!r}: choose from {', '.join(r.id for r in (*RECIPES, *extra))}"
    )
