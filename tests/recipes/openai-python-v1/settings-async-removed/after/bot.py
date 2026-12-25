import os
import openai as oai

oai.api_key = "sk-test"
oai.organization = "org-1"
oai.api_base = "https://proxy.example.com/v1"
async_client = oai.AsyncOpenAI(
    api_key=oai.api_key or os.environ.get("OPENAI_API_KEY", "none"),
    organization=oai.organization,
    base_url=oai.api_base,
)


async def reply(text):
    resp = await async_client.chat.completions.create(model="gpt-4o", messages=[])
    return resp.choices[0].message.content


def old_edit(text):
    return oai.Edit.create(model="text-davinci-edit-001", input=text, instruction="fix")


def configure(key):
    oai.api_key = key
