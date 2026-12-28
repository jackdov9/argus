"""Model prices from a file (label/model_prices.py): a capped run can use a model outside OpenAI's list."""
import importlib
import json

import pytest

from label import model_prices


def test_prices_are_per_million_tokens(tmp_path):
    p = tmp_path / "prices.json"
    p.write_text(json.dumps({"models": {"m": {"input": 2, "cached_input": 0.5, "output": 8}}}))
    assert model_prices.load(p) == {"m": ((2e-6, 5e-7, 8e-6), (2e-6, 5e-7, 8e-6))}
    p.write_text(json.dumps({"models": {"m": {"input": -1, "cached_input": 0, "output": 0}}}))
    with pytest.raises(ValueError):
        model_prices.load(p)
    assert model_prices.load(tmp_path / "none.json") == {}


def test_a_listed_price_lets_a_cap_cover_the_model(tmp_path, monkeypatch):
    from label import harness
    content = [{"type": "text", "text": "x" * 4000}]
    with pytest.raises(ValueError, match="No verified pricing rates"):
        harness.final_cost_bound(content, 64000, model="openai/priced-model", require_known_pricing=True)
    p = tmp_path / "prices.json"
    p.write_text(json.dumps({"models": {"priced-model": {"input": 1, "cached_input": 1, "output": 10},
                                        "free-model": {"input": 0, "cached_input": 0, "output": 0}}}))
    monkeypatch.setenv("ARGUS_MODEL_PRICES", str(p))
    importlib.reload(harness)
    try:
        bound = harness.final_cost_bound(content, 64000, model="openai/priced-model", require_known_pricing=True)
        assert bound >= 64000 * 10e-6 > 0
        assert harness.final_cost_bound(content, 64000, model="openai/free-model", require_known_pricing=True) == 0
        usage = {"prompt_tokens": 1000, "completion_tokens": 500}
        assert harness.openai_list_cost("openai/free-model", usage) == 0
        assert harness._verified_final_cost(usage, "openai/free-model") == (0.0, "estimate")
    finally:
        monkeypatch.delenv("ARGUS_MODEL_PRICES")
        importlib.reload(harness)


def test_the_shipped_file_prices_the_local_model_at_zero():
    assert model_prices.load()["DeepSeek-V4.1-Flash"] == ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
