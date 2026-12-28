"""Prices of models beyond OpenAI's list (label/harness.py OPENAI_PRICES), read from a JSON file, so a spend cap can
cover a model served by another OpenAI-compatible endpoint (label/endpoint.py), a local one at price 0.

The file is ARGUS_MODEL_PRICES, or configs/model_prices.json. It is data, not code: changing a price does not change
the request identity (label/harness.py request_implementation follows Python imports only), so labels already made
stay current. Prices are USD per million tokens:

    {"models": {"DeepSeek-V4.1-Flash": {"input": 0, "cached_input": 0, "output": 0}}}

An optional "long" entry of the same form gives the prices from label/harness.py LONG_PROMPT_TOKENS prompt tokens.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

DEFAULT = Path(__file__).resolve().parent.parent / "configs" / "model_prices.json"


def _rates(entry: dict, model: str) -> tuple[float, float, float]:
    values = []
    for key in ("input", "cached_input", "output"):
        v = entry.get(key)
        if type(v) not in (int, float) or not math.isfinite(v) or v < 0:
            raise ValueError(f"model price {model}.{key} must be a non-negative number of USD per million tokens")
        values.append(v / 1e6)
    return tuple(values)


def load(path: str | os.PathLike | None = None) -> dict:
    """{model name without its provider prefix: ((input, cached, output), (long input, long cached, long output))},
    per token; {} when there is no file."""
    p = Path(path or os.environ.get("ARGUS_MODEL_PRICES") or DEFAULT)
    if not p.is_file():
        return {}
    models = json.loads(p.read_text()).get("models") or {}
    out = {}
    for model, entry in models.items():
        short = _rates(entry, model)
        out[str(model)] = (short, _rates(entry["long"], model) if isinstance(entry.get("long"), dict) else short)
    return out
