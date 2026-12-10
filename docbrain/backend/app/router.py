"""Pick the right OpenRouter model for each question.

Not every model can read every kind of input: only some accept images, context windows differ by 100x, and small
models struggle with analysis/charts. The router looks at the question, chat history and retrieved files, then
returns an ordered shortlist (best first) so the caller can fall through if a model is rate limited or unavailable.
"""
import math
import re

COMPLEX = re.compile(
    r"\b(analy[sz]e|analysis|compare|comparison|why|calculate|forecast|predict|trend|correlat\w*|insights?|chart|graph|plot|"
    r"kpis?|dashboard|diagram|flow(chart)?|step[- ]by[- ]step|in detail|reason\w*|code|optimi[sz]e|evaluate|report|"
    r"table|breakdown|summari[sz]e all)\b", re.I)
VISION = re.compile(
    r"\b(images?|photos?|pictures?|screenshots?|logos?|scans?|scanned|handwrit\w+|jpe?g|png|look at|what('s| is) (in|on) )\b", re.I)
BIG = ("ultra", "pro", "large", "opus", "sonnet", "max", "reason", "think", "r1", "gpt-5", "gpt-4.1", "super")
REASONING = ("reason", "think", "r1")  # these spend many hidden tokens before answering
SMALL = ("mini", "nano", "lite", "lightning", "flash", "haiku", "small", "tiny", "instant")


def size_b(m: dict) -> float | None:
    """Parameter count in billions guessed from the id (e.g. 'llama-70b', 'gemma-26b-a4b')."""
    hit = re.search(r"(\d+(?:\.\d+)?)b\b", m["id"].lower())
    return float(hit.group(1)) if hit else None


def strength(m: dict) -> float:
    """Rough capability score (higher = stronger). Only used to order candidates."""
    s = math.log2(size_b(m)) if size_b(m) else 5.5
    name = (m["id"] + " " + m.get("name", "")).lower()
    s += 1.5 * any(k in name for k in BIG) - 1.5 * any(k in name for k in SMALL)
    return s


def classify(question: str, history: list[dict], excerpt_chars: int, image_count: int) -> dict:
    hist_chars = sum(len(str(h.get("content", ""))) for h in (history or [])[-6:])
    est = int((excerpt_chars + hist_chars + len(question)) / 3.5) + 1500
    complex_ = bool(COMPLEX.search(question)) or len(question) > 220 or len(history or []) > 6
    return {"vision": image_count > 0, "complex": complex_, "tokens": est}


def wants_images(question: str) -> bool:
    return bool(VISION.search(question))


def _reasons(m: dict) -> bool:
    return any(k in (m["id"] + " " + m.get("name", "")).lower() for k in REASONING)


def rank(models: list[dict], need: dict, prefer_free: bool = True, limit: int = 5) -> list[dict]:
    """Ordered shortlist [{'id', 'reason'}], best first.

    prefer_free=True means free models ONLY (never silently falls back to a paid one). Efficiency matters: non-reasoning models
    are preferred, and quick lookups get a small fast model rather than the biggest one, so far fewer tokens are spent.
    """
    def ok(m, free_only, ctx):
        if need["vision"] and "image" not in (m.get("input") or []):
            return False
        if free_only and not m.get("free"):
            return False
        return not ctx or (m.get("context") or 0) >= need["tokens"] * 1.5

    steps = ((True, True), (True, False)) if prefer_free else ((False, True), (False, False))
    pool = []
    for free_only, ctx in steps:
        pool = [m for m in models if ok(m, free_only, ctx)]
        if pool:
            break
    if need["complex"] or need["vision"]:
        # strong enough, but past ~70B the extra size is not worth the cost
        pool.sort(key=lambda m: (-(min(strength(m), math.log2(70) + 1.5) - 1.5 * _reasons(m)), -(m.get("context") or 0), m["id"]))
        why = "complex question" if need["complex"] else "image question"
    else:
        target = math.log2(12)  # quick lookups: a small, fast, non-reasoning model is plenty
        pool.sort(key=lambda m: (abs(strength(m) - target) + 2.5 * _reasons(m), -(m.get("context") or 0), m["id"]))
        why = "quick lookup"
    notes = []
    if need["vision"]:
        notes.append("reads images")
    if need["tokens"] > 24000:
        notes.append(f"long context (~{need['tokens'] // 1000}k tokens)")
    reason = ", ".join([why] + notes)
    out = [{"id": m["id"], "reason": reason + (" (free)" if m.get("free") else "")} for m in pool[:limit]]
    if prefer_free and not need["vision"] and not any(o["id"] == "openrouter/free" for o in out):
        out.append({"id": "openrouter/free", "reason": "free router (fallback)"})
    return out
