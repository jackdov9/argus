"""An OpenAI-compatible endpoint from the environment (label/endpoint.py), named but never recorded by address."""
import importlib
import io
import json

import pytest

from label import endpoint


def test_default_is_openai(monkeypatch):
    monkeypatch.delenv("ARGUS_OPENAI_BASE_URL", raising=False)
    monkeypatch.delenv("ARGUS_ENDPOINT_NAME", raising=False)
    assert endpoint.chat_url() == "https://api.openai.com/v1/chat/completions" and endpoint.name() == "openai"


def test_base_url_and_name_from_the_environment(monkeypatch):
    monkeypatch.setenv("ARGUS_OPENAI_BASE_URL", "http://127.0.0.1:30000/v1/")
    assert endpoint.chat_url() == "http://127.0.0.1:30000/v1/chat/completions" and endpoint.name() == "custom"
    monkeypatch.setenv("ARGUS_ENDPOINT_NAME", "local")
    assert endpoint.name() == "local"
    monkeypatch.setenv("ARGUS_ENDPOINT_NAME", "http://secret-host")
    with pytest.raises(ValueError):
        endpoint.name()


def test_an_openai_key_call_goes_to_the_configured_endpoint(monkeypatch):
    monkeypatch.setenv("ARGUS_OPENAI_BASE_URL", "http://127.0.0.1:30000/v1")
    from label import harness
    importlib.reload(harness)
    seen = {}

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout):
        seen["url"], seen["body"] = req.full_url, json.loads(req.data)
        return Resp(json.dumps({"choices": [{"message": {"content": "{}"}}],
                                "usage": {"prompt_tokens": 10, "completion_tokens": 2}}).encode())

    try:
        monkeypatch.setattr(harness.urllib.request, "urlopen", fake_urlopen)
        harness.call_model([{"type": "text", "text": "x"}], "openai/DeepSeek-V4.1-Flash", "medium", "local", 100, 60)
        assert seen["url"] == "http://127.0.0.1:30000/v1/chat/completions"
        assert seen["body"]["model"] == "DeepSeek-V4.1-Flash"
    finally:
        monkeypatch.delenv("ARGUS_OPENAI_BASE_URL")
        importlib.reload(harness)
