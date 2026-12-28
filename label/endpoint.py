"""Where a call that does not go to OpenRouter is sent: OpenAI's API, or any OpenAI-compatible endpoint (a local
server, another provider) whose base URL is in ARGUS_OPENAI_BASE_URL, e.g. http://127.0.0.1:30000/v1.

The address can carry credentials or name a private host, so it lives in the environment only: run.json, the log and
every output name the endpoint by ARGUS_ENDPOINT_NAME (letters, digits, . _ -), or "openai" for OpenAI's own API and
"custom" for an unnamed other one.
"""
from __future__ import annotations

import os
import re

DEFAULT_BASE_URL = "https://api.openai.com/v1"


def base_url() -> str:
    return os.environ.get("ARGUS_OPENAI_BASE_URL", "").strip().rstrip("/") or DEFAULT_BASE_URL


def chat_url() -> str:
    return base_url() + "/chat/completions"


def name() -> str:
    given = os.environ.get("ARGUS_ENDPOINT_NAME", "").strip()
    if given:
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,40}", given):
            raise ValueError("ARGUS_ENDPOINT_NAME must be 1-40 letters, digits, '.', '_' or '-'")
        return given
    return "openai" if base_url() == DEFAULT_BASE_URL else "custom"
