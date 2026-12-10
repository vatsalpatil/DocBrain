"""Answer questions from retrieved chunks via OpenRouter (any model) with offline fallback."""
import os

import httpx

URL = "https://openrouter.ai/api/v1/chat/completions"


def summarize(text: str):
    """AI summary of one document, or None when no key is configured."""
    if not os.getenv("OPENROUTER_API_KEY"):
        return None
    return answer("Summarize this document and list its key insights.", [{"doc_id": 0, "name": "document", "snippet": "", "text": text[:6000]}])["answer"]


def answer(question: str, hits: list[dict]) -> dict:
    key = os.getenv("OPENROUTER_API_KEY")
    if not hits:
        return {"answer": "No matching content found in your documents.", "model": None, "sources": []}
    sources = [{"doc_id": h["doc_id"], "name": h["name"]} for h in hits]
    if not key:
        return {"answer": "(No OPENROUTER_API_KEY set - showing best matches)\n\n" +
                "\n---\n".join(f'{h["name"]}: {h["snippet"]}' for h in hits), "model": None, "sources": sources}
    model = os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free")
    ctx = "\n\n".join(f'[{h["name"]}]\n{h["text"]}' for h in hits)
    r = httpx.post(URL, timeout=60, headers={"Authorization": f"Bearer {key}"}, json={
        "model": model,
        "messages": [{"role": "system", "content": "Answer using only the provided document excerpts. Cite file names. If unsure, say so."},
                     {"role": "user", "content": f"Excerpts:\n{ctx}\n\nQuestion: {question}"}]})
    r.raise_for_status()
    return {"answer": r.json()["choices"][0]["message"]["content"], "model": model, "sources": sources}
