"""Settings + key pool. Keys and model live in a local JSON file; token usage in another.
Env var OPENROUTER_API_KEY is used only when no keys were added in the UI."""
import json
import os
import threading
import time
import uuid

_lock = threading.RLock()


def _path():
    return os.getenv("DOCBRAIN_SETTINGS", "settings.json")


def _usage_path():
    return os.path.join(os.path.dirname(os.path.abspath(_path())), "usage.json")


def _read(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write(p, data):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f)


def load() -> dict:
    d = _read(_path())
    if "openrouter_key" in d:  # migrate the old single-key format
        old = d.pop("openrouter_key")
        if old and not d.get("keys"):
            d["keys"] = [{"id": uuid.uuid4().hex[:8], "label": "Key 1", "key": old, "enabled": True}]
        d.setdefault("keys", [])
        _write(_path(), d)  # persist so the key keeps a stable id
    d.setdefault("keys", [])
    return d


def _save(d):
    with _lock:
        _write(_path(), d)


def model() -> str:
    return load().get("model") or os.getenv("OPENROUTER_MODEL") or "openrouter/free"


def set_model(m: str):
    with _lock:
        d = load(); d["model"] = m; _save(d)


def model_mode() -> str:
    return "manual" if load().get("model_mode") == "manual" else "auto"


def prefer_free() -> bool:
    return load().get("prefer_free", True)


def token_budget() -> int:
    return max(0, int(load().get("token_budget", 0) or 0))


def reset_usage():
    """Zero every key's token/request counters (start a new budget period). Keeps cooldowns."""
    with _lock:
        u = _read(_usage_path())
        for s in u.values():
            s.update(requests=0, prompt_tokens=0, completion_tokens=0, errors=0); s.pop("last_error", None)
        _write(_usage_path(), u)


def memory_on() -> bool:
    return load().get("memory", True)


def tracking_on() -> bool:
    return load().get("tracking", True)


def mcp_on() -> bool:
    return load().get("mcp_enabled", True)


def set_prefs(mode: str | None = None, prefer_free_: bool | None = None, budget: int | None = None, memory: bool | None = None, tracking: bool | None = None, mcp_enabled: bool | None = None):
    with _lock:
        d = load()
        if budget is not None: d["token_budget"] = max(0, int(budget))
        if mode in ("auto", "manual"): d["model_mode"] = mode
        if prefer_free_ is not None: d["prefer_free"] = bool(prefer_free_)
        if memory is not None: d["memory"] = bool(memory)
        if tracking is not None: d["tracking"] = bool(tracking)
        if mcp_enabled is not None: d["mcp_enabled"] = bool(mcp_enabled)
        _save(d)


def add_key(label: str, key: str) -> dict:
    with _lock:
        d = load()
        k = {"id": uuid.uuid4().hex[:8], "label": label.strip() or f"Key {len(d['keys']) + 1}", "key": key.strip(), "enabled": True}
        d["keys"].append(k)
        _save(d)
    return k


def remove_key(kid: str):
    with _lock:
        d = load(); d["keys"] = [k for k in d["keys"] if k["id"] != kid]; _save(d)
        u = _read(_usage_path()); u.pop(kid, None); _write(_usage_path(), u)


def update_key(kid: str, enabled: bool | None = None, label: str | None = None):
    with _lock:
        d = load()
        for k in d["keys"]:
            if k["id"] == kid:
                if enabled is not None: k["enabled"] = enabled
                if label: k["label"] = label.strip()
        _save(d)
        if enabled:
            u = _read(_usage_path()); u.get(kid, {}).pop("exhausted_until", None); _write(_usage_path(), u)


def all_keys() -> list[dict]:
    ks = load()["keys"]
    env = os.getenv("OPENROUTER_API_KEY")
    return ks or ([{"id": "env", "label": "Environment key", "key": env, "enabled": True}] if env else [])


def api_key():
    ks = [k for k in all_keys() if k["enabled"]]
    return ks[0]["key"] if ks else None


# ---- usage + rotation ----
def usage() -> dict:
    return _read(_usage_path())


def record(kid: str, prompt=0, completion=0, error: str | None = None, cooldown: float = 0):
    with _lock:
        u = _read(_usage_path())
        s = u.setdefault(kid, {"requests": 0, "prompt_tokens": 0, "completion_tokens": 0, "errors": 0})
        if error:
            s["errors"] += 1; s["last_error"] = error
            if cooldown: s["exhausted_until"] = time.time() + cooldown
        else:
            s["requests"] += 1
            s["prompt_tokens"] += int(prompt or 0); s["completion_tokens"] += int(completion or 0)
            s.pop("exhausted_until", None); s.pop("last_error", None)
        _write(_usage_path(), u)


def candidates() -> list[dict]:
    """Enabled keys not cooling down, in order; cooling ones are appended last as a final resort."""
    u, now = usage(), time.time()
    ks = [k for k in all_keys() if k["enabled"]]
    ready = [k for k in ks if u.get(k["id"], {}).get("exhausted_until", 0) <= now]
    return ready + [k for k in ks if k not in ready]


def public() -> dict:
    u, now = usage(), time.time()
    keys = [{"id": k["id"], "label": k["label"], "hint": "..." + k["key"][-4:], "enabled": k["enabled"],
             "exhausted": u.get(k["id"], {}).get("exhausted_until", 0) > now} for k in all_keys()]
    return {"keys": keys, "has_key": any(k["enabled"] for k in keys), "model": model(),
            "model_mode": model_mode(), "prefer_free": prefer_free(), "token_budget": token_budget(), "memory": memory_on(), "tracking": tracking_on(), "mcp_enabled": mcp_on()}
