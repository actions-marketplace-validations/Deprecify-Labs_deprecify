"""A key of every kind that is looked for, made up here while the tests run, so that no file of
this repository holds text that looks like a key."""

import base64
import random
import string
import zlib

_DIGITS = string.digits + string.ascii_uppercase + string.ascii_lowercase
HEX, NUMBERS = "0123456789abcdef", string.digits
_dice = random.Random(4)  # the same ones each time


def _some(size, letters=string.ascii_letters + string.digits):
    return "".join(_dice.choice(letters) for _ in range(size))


def _summed():
    """What GitHub and npm write: 30 characters, and six that are a sum of them."""
    body, left, sums = _some(30), 0, ""
    left = zlib.crc32(body.encode())
    while left:
        left, digit = divmod(left, 62)
        sums = _DIGITS[digit] + sums
    return body + sums.rjust(6, "0")


def _private():
    inner = _dice.randbytes(600)
    body = base64.b64encode(b"\x30\x82" + len(inner).to_bytes(2, "big") + inner).decode()
    lines = "\n".join(body[i : i + 64] for i in range(0, len(body), 64))
    return f"-----BEGIN RSA PRIVATE {'KEY'}-----\n{lines}\n-----END RSA PRIVATE {'KEY'}-----"


KEYS = {
    "aws": "AKIA" + _some(16, string.ascii_uppercase + "234567") + "\nsecret=" + _some(40),
    "github": "ghp_" + _summed(),
    "npm": "npm_" + _summed(),
    "pypi": "pypi-" + "AgEI" + _some(130),
    "openai": "sk-proj-" + _some(74) + "T3Blbk" + "FJ" + _some(74),
    "anthropic": "sk-ant-" + "api03-" + _some(93) + "AA",
    "openrouter": "sk-or-" + "v1-" + _some(64, HEX),
    "groq": "gsk_" + _some(52),
    "huggingface": "hf_" + _some(34),
    "replicate": "r8_" + _some(37),
    "langsmith": "lsv2_" + "pt_" + _some(32, HEX) + "_" + _some(10, HEX),
    "google": "AI" + "za" + _some(35),
    "stripe": "sk_" + "live_" + _some(99),
    "slack": "xoxb-" + _some(12, NUMBERS) + "-" + _some(12, NUMBERS) + "-" + _some(24),
    "sendgrid": "SG." + _some(22) + "." + _some(43),
    "gitlab": "glpat-" + _some(20),
    "digitalocean": "dop_" + "v1_" + _some(64, HEX),
    "shopify": "shpat_" + _some(32, HEX),
    "telegram": _some(10, "123456789") + ":AA" + _some(33),
    "discord": "https://discord.com/api/" + "webhooks/" + _some(18, "123456789") + "/" + _some(68),
    "azure": "AccountKey=" + _some(86) + "==",
    "private": _private(),
}


def seen(key: str, text: str) -> bool:
    """Whether a good part of the key's own letters can be read in the text."""
    inner = "".join(key.split("\n")[1:-1]) if key.startswith("-----") else key
    return any(inner[at : at + 12] in text for at in range(12, len(inner) - 11))
