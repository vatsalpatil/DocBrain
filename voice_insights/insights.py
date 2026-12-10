"""Turn a transcript into structured insights.

Two backends, combined as a fallback chain: an LLM (Claude API) for quality,
and a rule-based extractor that works offline. Each platform's limits are
handled explicitly: the LLM may be unavailable/slow, so the rules always answer.
"""
import json
import os
import re
from collections import Counter

STOP = set("the a an and or but to of in on for with is are was were be it this that i you we they at as by from".split())
ACTION = re.compile(r"\b(need to|should|must|let's|please|will)\b[^.!?]*[.!?]?", re.I)


def rule_based(text: str) -> dict:
    words = [w for w in re.findall(r"[a-z']+", text.lower()) if w not in STOP and len(w) > 2]
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return {
        "summary": " ".join(sentences[:2]),
        "keywords": [w for w, _ in Counter(words).most_common(5)],
        "action_items": [m.group(0).strip() for m in ACTION.finditer(text)],
        "backend": "rules",
    }


def llm(text: str) -> dict:
    import anthropic  # optional dependency

    msg = anthropic.Anthropic().messages.create(
        model=os.getenv("CLAUDE_MODEL", "claude-haiku-5-5"),
        max_tokens=500,
        messages=[{"role": "user", "content":
                   'Return only JSON {"summary":str,"keywords":[str],"action_items":[str]} for:\n' + text}],
    )
    raw = re.sub(r"^```(?:json)?|```$", "", msg.content[0].text.strip(), flags=re.M).strip()
    out = json.loads(raw)
    out["backend"] = "claude"
    return out


def ollama(text: str) -> dict:
    """Free, local LLM via Ollama's HTTP API (no key, no cost)."""
    import urllib.request

    body = json.dumps({"model": os.getenv("OLLAMA_MODEL", "llama3.2"), "stream": False, "format": "json",
                       "prompt": 'Return JSON {"summary":str,"keywords":[str],"action_items":[str]} for:\n' + text}).encode()
    req = urllib.request.Request("http://localhost:11434/api/generate", body, {"Content-Type": "application/json"})
    out = json.loads(json.loads(urllib.request.urlopen(req, timeout=60).read())["response"])
    out["backend"] = "ollama"
    return out


def analyse(text: str) -> dict:
    if os.getenv("USE_OLLAMA"):
        try:
            return ollama(text)
        except Exception:
            pass
    if os.getenv("ANTHROPIC_API_KEY"):
        try:
            return llm(text)
        except Exception:
            pass  # degrade gracefully to offline rules
    return rule_based(text)
