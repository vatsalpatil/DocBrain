"""User settings (OpenRouter key/model) saved to a local JSON file; env vars are the fallback."""
import json
import os


def _path():
    return os.getenv("DOCBRAIN_SETTINGS", "settings.json")


def load() -> dict:
    try:
        return json.load(open(_path(), encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(**kw):
    data = {**load(), **{k: v for k, v in kw.items() if v is not None}}
    with open(_path(), "w", encoding="utf-8") as f:
        json.dump(data, f)


def api_key():
    return load().get("openrouter_key") or os.getenv("OPENROUTER_API_KEY")


def model():
    return load().get("model") or os.getenv("OPENROUTER_MODEL") or "meta-llama/llama-3.3-70b-instruct:free"


def public() -> dict:
    k = api_key()
    return {"has_key": bool(k), "key_hint": f"...{k[-4:]}" if k else "", "model": model()}
