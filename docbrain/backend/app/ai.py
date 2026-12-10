"""Answer questions from retrieved chunks via OpenRouter (any model) with offline fallback."""
import os

import httpx

from . import settings

URL = "https://openrouter.ai/api/v1/chat/completions"


def summarize(text: str):
    """AI summary of one document, or None when no key is configured."""
    if not settings.api_key():
        return None
    return answer("Summarize this document and list its key insights.", [{"doc_id": 0, "name": "document", "snippet": "", "text": text[:6000]}])["answer"]


def answer(question: str, hits: list[dict]) -> dict:
    key = settings.api_key()
    if not hits:
        return {"answer": "No matching content found in your documents.", "model": None, "sources": []}
    sources = [{"doc_id": h["doc_id"], "name": h["name"]} for h in hits]
    if not key:
        return {"answer": "(No OpenRouter key set - open Settings - showing best matches)\n\n" +
                "\n---\n".join(f'{h["name"]}: {h["snippet"]}' for h in hits), "model": None, "sources": sources}
    model = settings.model()
    ctx = "\n\n".join(f'[{h["name"]}]\n{h["text"]}' for h in hits)
    r = httpx.post(URL, timeout=60, headers={"Authorization": f"Bearer {key}"}, json={
        "model": model,
        "messages": [{"role": "system", "content": "Answer using only the provided document excerpts. Cite file names. If unsure, say so."},
                     {"role": "user", "content": f"Excerpts:\n{ctx}\n\nQuestion: {question}"}]})
    r.raise_for_status()
    return {"answer": r.json()["choices"][0]["message"]["content"], "model": model, "sources": sources}


def list_models() -> list[dict]:
    """Models available on OpenRouter, free ones first."""
    r = httpx.get("https://openrouter.ai/api/v1/models", timeout=30)  # public endpoint, no key needed
    r.raise_for_status()
    out = []
    for m in r.json().get("data", []):
        if (m.get("architecture") or {}).get("output_modalities", ["text"]) != ["text"]:  # chat models only
            continue
        p = m.get("pricing") or {}
        free = str(p.get("prompt", "1")) in ("0", "0.0") and str(p.get("completion", "1")) in ("0", "0.0")
        out.append({"id": m["id"], "name": m.get("name", m["id"]), "free": free, "context": m.get("context_length")})
    return sorted(out, key=lambda x: (not x["free"], x["name"].lower()))


def describe_error(e: Exception) -> str:
    if isinstance(e, httpx.HTTPStatusError):
        code = e.response.status_code
        if code in (401, 403):
            return "OpenRouter rejected the token - check it in Settings."
        if code == 429:
            return "OpenRouter rate limit reached - try again shortly or pick another model."
        return f"OpenRouter error {code} - the chosen model may be unavailable."
    return f"Could not reach OpenRouter: {e}"
