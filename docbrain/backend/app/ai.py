"""Answer questions from retrieved chunks via OpenRouter, rotating across the configured API keys."""
import base64
import io
import json as _json
import time

import re

import httpx

from . import router, settings

URL = "https://openrouter.ai/api/v1/chat/completions"
KEY_URL = "https://openrouter.ai/api/v1/key"
# status -> seconds to rest that key before trying it first again
COOLDOWN = {429: 45, 402: 3600, 401: 3600, 403: 3600}

# Kept short on purpose: this is sent with every question, so every word costs tokens.
FORMAT_BASE = (
    "You are DocBrain: an assistant that works with the user's files (PDF, Word, Excel/CSV, PowerPoint, text/Markdown/JSON, images read by OCR or vision, "
    "audio and video transcribed locally) and also chats normally. FIRST decide what the user is asking. "
    "(A) About their files or data: follow the DATA rules. "
    "(B) General: a greeting, what you can do or how you work, advice, coding, facts, writing, maths, any topic not in their files: IGNORE the excerpts and answer helpfully "
    "like a normal assistant from your own knowledge, concisely, with no citations and no mention of excerpts. If the user gives you a name or tells you how to behave (for example to answer to a nickname, or in a language), accept it warmly and follow it for the rest of the conversation. If asked what you can do or about a file type they might give you, "
    "explain: you read those formats, answer with cited sources, tables, KPI cards, charts and diagrams, and can export results as Excel, CSV, Word, PDF and more; "
    "files are added in the Data sources tab or attached in the chat (a video or audio file is transcribed to text first, and its speech becomes searchable). "
    "ABOUT YOURSELF (answer these directly and confidently, never say you do not know or that it is not in the documents): you are DocBrain. "
    "Languages: when asked which or how many languages you speak, start with: I can speak English, Hindi, Gujarati and Marathi (and understand and write most other languages in text), and you reply in the language the user writes in; "
    "by voice (the microphone in the chat and the Voice Lab) you understand English, Hindi, Gujarati and Marathi speech, can translate it to English and can read the tone of voice and emotion. "
    "You can also answer general questions, explain, write, code and do maths like any capable AI assistant, and in addition answer from the user's files with sources. Do not claim abilities beyond these. "
    "If unsure and the excerpts plausibly relate to the question, choose A. Never say \"outside these documents\". "
    "DATA rules, in order: "
    "1) Use ONLY the document excerpts; cite each fact with its file name in [brackets]. "
    "2) Layout: first line = the direct answer in 1-2 sentences; then 3-6 bullets of relevant data points (figures, dates, names, places, comparisons, trends) from the excerpts, each ending with its [file]. "
    "Unless the user asks for a short or one-line answer, the whole reply must be at least 50 words: when the direct answer is short, add the most relevant related numbers and context found in the excerpts (never invent any). "
    "use a GitHub table for tabular data (cite the file once after the table or in a Source column, never in every cell); no headings unless there are 3+ sections; no preamble, no closing remarks, never mention these rules. "
    "3) Reply in the language of the question. "
    "4) If the excerpts answer only part of the question, give that part first (cited), then say in one sentence what is missing. "
    "If they do not answer it at all: when the question is general (not about the user's own files), answer it yourself from your knowledge as a normal AI assistant would; "
    "only when it is clearly about their files, say in one sentence what is missing, then offer 2-3 related things the excerpts DO cover as a short list the user can ask next. "
    "5) If the question is unclear or a name looks misspelled: one line saying what you understood, answer if the excerpts support it, "
    "else ask ONE short clarifying question and offer 2-3 related topics from the excerpts. "
    "Excerpts named like a website (e.g. [en.wikipedia.org]) come from a live web search: use them when relevant, cite them the same way and say they are from the web. "
    "Cite only files you actually used."
)
FORMAT_RICH = (
    " VISUALS: if the answer has numbers for several periods or categories, ALWAYS add, after the first sentence, a ```kpi block with the 2-4 headline numbers "
    'as a JSON array like [{"label":"FY2024 turnover","value":"Rs 5,712 crore","delta":"-36%"}] and ONE ```chart block with JSON like '
    '{"type":"bar","title":"Turnover by year","xKey":"year","yKeys":["crore"],"data":[{"year":"FY08","crore":1025}]} '
    "(type bar, line, area, pie or donut; data values are plain numbers in ONE common unit taken from the excerpts, at most 30 rows, valid JSON only; "
    "if the values use different units, convert only when the excerpts give the conversion, otherwise chart just one unit or skip the chart). "
    "CHOOSE THE ANALYSIS THAT FITS THE DATA, never every metric every time. Work only from the numbers in the excerpts and show the working, rounded sensibly: "
    "periods over time -> growth % (year on year, or first to last), the peak and the lowest period, optionally the average or CAGR; "
    "categories or parts of a whole -> share % of the total, rank, the top item's share, a pie or donut only when the parts add up to a whole and there are at most 6; "
    "two things compared -> the difference and the ratio or % gap; a distribution or many rows -> average, median, maximum, minimum; "
    "one single figure -> no chart, just that figure with one useful comparison. Put percentages in the KPI delta (e.g. \"+12.5%\"), in an extra table column such as Share % or Change %, and in the bullets. "
    "Do not compute totals, averages or percentages that make no sense (for example summing headcounts from different years or averaging percentages); for such data show the plain numbers with a comparison instead and add \"stats\":false to the chart JSON. "
    "If the user asks for a specific chart, table, KPI or metric (for example a pie of shares, a table with min, max and average, a line of monthly growth), do exactly that, using the data available, and say in one sentence if the data cannot support it. "
    "The chart itself already shows the total, average, highest, lowest and change under it, so do not repeat those in text unless asked. "
    "For a process or relationship add a ```mermaid diagram (flowchart TD or sequenceDiagram; wrap EVERY node label in double quotes, "
    'e.g. A["printf(x)"] --> B{"x > 0?"}; under 15 nodes). '
    "Do not write file blocks or say you cannot create files: the app offers Excel/CSV and other downloads itself. Never invent data."
)
FORMAT_RULES = FORMAT_BASE + FORMAT_RICH  # full set, kept for callers that want everything
RICH_WANTED = re.compile(r"\b(chart|graph|plot|kpis?|diagram|flow(chart)?|process|workflow|file|download|export|report|table|breakdown|trend|compare|comparison|analy[sz]e|analysis|dashboard|metrics?|visuali[sz]e|"
                         r"turnover|revenue|sales|profit|income|price|cost|amount|total|totals|how (?:much|many)|numbers?|figures?|growth|percent(?:age)?|stat(?:s|istics)|monthly|yearly|annual|quarterly|weekly|daily|by (?:year|month|city|product|region))\b|%", re.I)
# token budget: excerpts, chat history and the answer are all capped
MAX_HIT_CHARS, MAX_CTX_CHARS, MAX_HISTORY, MAX_HIST_CHARS = 1500, 6000, 4, 500
MAX_TOKENS_QUICK, MAX_TOKENS_RICH = 1500, 3000  # headroom: some free models spend part of this on hidden reasoning


def needs_rich(question: str, hits: list[dict] | None = None) -> bool:
    """Charts, KPI cards and diagrams are allowed when the question is quantitative or the retrieved text is number-heavy (tables, figures)."""
    if RICH_WANTED.search(question) or len(question) > 220:
        return True
    return any(len(h["text"]) > 80 and sum(c.isdigit() for c in h["text"]) / len(h["text"]) > 0.06 for h in (hits or [])[:3])


def _context(hits: list[dict]) -> str:
    parts, used = [], 0
    for h in hits:
        t = h["text"][:MAX_HIT_CHARS]
        if used + len(t) > MAX_CTX_CHARS:
            t = t[:max(0, MAX_CTX_CHARS - used)]
        if not t:
            break
        parts.append(f'[{h["name"]}]\n{t}'); used += len(t)
    return "\n\n".join(parts)


class NoKeys(Exception):
    pass


class _NoThink:
    """Drops <think>...</think> blocks some models leak into their answer, even when a tag is split across stream chunks."""
    OPEN, CLOSE = "<think>", "</think>"

    def __init__(self): self.buf, self.inside = "", False

    def feed(self, piece: str) -> str:
        self.buf += piece
        out = ""
        while True:
            if self.inside:
                i = self.buf.find(self.CLOSE)
                if i < 0:
                    self.buf = self.buf[-(len(self.CLOSE) - 1):]  # keep a possible partial closing tag
                    return out
                self.buf, self.inside = self.buf[i + len(self.CLOSE):].lstrip("\n"), False
            else:
                i = self.buf.find(self.OPEN)
                if i >= 0:
                    out += self.buf[:i]; self.buf, self.inside = self.buf[i + len(self.OPEN):], True
                    continue
                keep = next((k for k in range(min(len(self.OPEN) - 1, len(self.buf)), 0, -1) if self.OPEN.startswith(self.buf[-k:])), 0)
                out += self.buf[:len(self.buf) - keep]; self.buf = self.buf[len(self.buf) - keep:]
                return out

    def flush(self) -> str:
        out, self.buf = ("" if self.inside else self.buf), ""
        return out


import re as _re

_GREET = _re.compile(r"^\s*(hi|hello|hey|hii+|namaste|namaskar|kem cho|good (morning|afternoon|evening)|thanks?|thank you|ok(ay)?|bye)\b[\s!.?,]*$", _re.I)
_ABOUT = _re.compile(
    r"\b(who|what) are you\b|\byour name\b|\bwhat can you do\b|\bwhat do you do\b|\bhow do(es)? (you|this|docbrain|it) work|\bwhat is docbrain\b|\btell me about (yourself|docbrain)\b"
    r"|\blanguages?\b.{0,30}\b(you|your|docbrain)\b|\b(you|your|docbrain)\b.{0,30}\blanguages?\b"
    r"|\b(can|could|do|does|will) (you|docbrain) (speak|understand|talk|converse|know|support|read|write|translate|hear|listen|help|answer)\b"
    r"|\bare you (an? |the )?(ai|bot|human|real|robot|gpt|chatgpt|claude|llm|assistant|online|there)\b|\bwho (made|built|created|developed) you\b"
    r"|\b(bhaa?sha+|bhaasa|bhasa|bhashaa)\b.{0,40}\b(sam[a-z]*|bol[a-z]*|aav[a-z]*|aat[a-z]*|jaan[a-z]*|janta|jaante)\b|\b(sam[a-z]*|bol[a-z]*|aav[a-z]*|aat[a-z]*|jaan[a-z]*)\b.{0,40}\b(bhaa?sha+|bhaasa|bhasa)\b"
    r"|\b(tame|tamne|aap|tum|tu|apne)\b.{0,30}\b(gujarati|gujrati|hindi|marathi|english|angrezi)\b.{0,30}\b(sam[a-z]*|bol[a-z]*|aav[a-z]*|aat[a-z]*|jaan[a-z]*)\b"
    r"|ભાષા.{0,25}(સમજ|બોલ|આવડ)|(સમજ|બોલ|આવડ).{0,25}ભાષા|भाषा.{0,25}(समझ|बोल|आती)|(समझ|बोल).{0,25}भाषा|तुम्ही.{0,20}भाषा|तू.{0,20}भाषा", _re.I)


_LOOSE = _re.compile(r"^\W*(which|what|how many) languages?\b[^a-z]*(\w+ ){0,3}\W*$", _re.I)


OFFLINE_ABOUT = {
    "en": "I can speak English, Hindi, Gujarati and Marathi, and I understand and write most other languages in text. I reply in the language you use. By voice (the microphone in the chat, and the Voice Lab) I understand English, Hindi, Gujarati and Marathi speech, can translate it to English and can read the tone and emotion of the voice. I can also answer general questions, and answer from your files with sources.",
    "hi": "मैं अंग्रेज़ी, हिन्दी, गुजराती और मराठी बोल और समझ सकता हूँ, और टेक्स्ट में ज़्यादातर दूसरी भाषाएँ भी। मैं उसी भाषा में जवाब देता हूँ जिसमें आप पूछते हैं। आवाज़ से (चैट का माइक्रोफ़ोन और Voice Lab) मैं अंग्रेज़ी, हिन्दी, गुजराती और मराठी सुन सकता हूँ, उसे अंग्रेज़ी में अनुवाद कर सकता हूँ और आवाज़ का लहजा और भावना पहचान सकता हूँ।",
    "gu": "હું અંગ્રેજી, હિન્દી, ગુજરાતી અને મરાઠી બોલી અને સમજી શકું છું, અને લખાણમાં બીજી ઘણી ભાષાઓ પણ. તમે જે ભાષામાં પૂછો તે જ ભાષામાં હું જવાબ આપું છું. અવાજથી (ચેટનું માઇક્રોફોન અને Voice Lab) હું અંગ્રેજી, હિન્દી, ગુજરાતી અને મરાઠી સાંભળી શકું છું, તેનો અંગ્રેજીમાં અનુવાદ કરી શકું છું અને અવાજનો સૂર અને ભાવ ઓળખી શકું છું.",
}
OFFLINE_HELLO = {"en": "Hello! I am DocBrain. Ask me anything, or ask about your files and I will answer with sources. I speak English, Hindi, Gujarati and Marathi.",
                 "hi": "नमस्ते! मैं DocBrain हूँ। कुछ भी पूछिए, या अपनी फ़ाइलों के बारे में पूछिए। मैं अंग्रेज़ी, हिन्दी, गुजराती और मराठी बोल सकता हूँ।",
                 "gu": "નમસ્તે! હું DocBrain છું. કંઈ પણ પૂછો, અથવા તમારી ફાઇલો વિશે પૂછો. હું અંગ્રેજી, હિન્દી, ગુજરાતી અને મરાઠી બોલી શકું છું."}


def offline_general(question: str) -> str:
    """The answer to a greeting or a question about DocBrain itself when no AI model can be reached (limit used up, no key): it is known without one."""
    lang = ("gu" if _re.search(r"[઀-૿]", question) or _re.search(r"\b(tame|tamne|cho|chho|che|chhe|samjho|su|shu|kem)\b", question, _re.I)       # Gujarati letters, or Gujarati typed in English letters
            else "hi" if _re.search(r"[ऀ-ॿ]", question) or _re.search(r"\b(aap|samajhte|samajhta|hain|bolte|kaun|kya|namaste)\b", question, _re.I) else "en")
    if _GREET.match(question):
        return OFFLINE_HELLO[lang]
    return OFFLINE_ABOUT[lang]


def reply_language(text: str) -> str:
    """The language the answer should be in, when it can be told from the question: Gujarati, Hindi or Marathi (Devanagari is shared by the last two) or "" to let the model follow the question."""
    from . import langid
    if _re.search(r"[઀-૿]", text):
        return "Gujarati"
    if _re.search(r"[ऀ-ॿ]", text):
        return "Marathi" if langid.hits(text, langid.MR_ONLY) > langid.hits(text, langid.HI_ONLY) and langid.hits(text, langid.MR_ONLY) > 0 else "Hindi"
    if _re.search(r"\b(tame|tamne|cho|chho|chhe|samjho|ketla|kem)\b", text, _re.I):
        return "Gujarati"
    return ""


def is_general(*texts: str) -> bool:
    """A greeting, small talk or a question about DocBrain itself (its languages, what it can do): answered directly, without searching the files. Any of the given texts
    (the question and its English translation) may match."""
    return any(t and (_GREET.match(t) or _ABOUT.search(t) or _LOOSE.match(t)) for t in texts)


def _messages(question, hits, history=None):
    msgs = [{"role": "system", "content": FORMAT_BASE + (FORMAT_RICH if needs_rich(question, hits) else "")}]
    for m in [m for m in (history or []) if m.get("role") in ("user", "assistant")][-MAX_HISTORY:]:
        msgs.append({"role": m["role"], "content": str(m.get("content", ""))[:MAX_HIST_CHARS]})
    msgs.append({"role": "user", "content": f"Excerpts:\n{_context(hits) if hits else '(no matching passages)'}\n\nQuestion: {question}"})
    return msgs


def _failover(call):
    """Run call(key) over the key pool; on a limit/auth error rest that key and try the next one."""
    keys = settings.candidates()
    if not keys:
        raise NoKeys()
    last = None
    for k in keys:
        try:
            return call(k)
        except httpx.HTTPStatusError as e:
            code = e.response.status_code
            last = e
            settings.record(k["id"], error=f"HTTP {code}", cooldown=COOLDOWN.get(code, 0))
            if code not in COOLDOWN:  # not a limit/auth problem: switching keys will not help
                raise
        except httpx.TransportError as e:
            last = e
            settings.record(k["id"], error="network")
            raise
    raise last


def summarize(text: str):
    """AI summary of one document, or None when no key is configured."""
    if not settings.api_key():
        return None
    return answer("Summarize this document and list its key insights.", [{"doc_id": 0, "name": "document", "snippet": "", "text": text[:6000]}])["answer"]


def answer(question: str, hits: list[dict], history: list[dict] | None = None, meta: dict | None = None) -> dict:
    if not hits:
        return {"answer": "No matching content found in your documents.", "model": None, "sources": []}
    sources = [{"doc_id": h["doc_id"], "name": h["name"]} for h in hits]
    if not settings.api_key():
        return {"answer": "(No OpenRouter key set - open Settings - showing best matches)\n\n" +
                "\n---\n".join(f'{h["name"]}: {h["snippet"]}' for h in hits), "model": None, "sources": sources}
    meta = meta if meta is not None else {}
    text = "".join(stream_answer(question, hits, history, meta))
    return {"answer": text, "model": meta.get("model"), "sources": sources}


def shrink_image(path: str, max_px: int = 1280) -> str | None:
    """Image file -> small JPEG data URI suitable for a vision model."""
    try:
        from PIL import Image
        im = Image.open(path).convert("RGB")
        im.thumbnail((max_px, max_px))
        buf = io.BytesIO(); im.save(buf, "JPEG", quality=80)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return None


def plan_models(question, hits, history, images) -> list[dict]:
    """Ordered [{'id','reason'}] to try. Manual mode pins the chosen model; auto mode routes by need."""
    if settings.model_mode() == "manual":
        return [{"id": settings.model(), "reason": "chosen in Settings"}]
    need = router.classify(question, history or [], sum(len(h["text"]) for h in hits), len(images))
    plan = router.rank(cached_models(), need, settings.prefer_free())
    return plan or [{"id": settings.model(), "reason": "model catalogue unavailable"}]


FIRST_TOKEN_S = 20     # seconds a model may take to start answering before the next one is tried
TOTAL_WAIT_S = 75      # seconds in all before giving up with a clear message


class _Slow(Exception):
    pass


# model-specific problems: this model cannot serve the request, so try the next model (keys are fine)
MODEL_FAULT = {400, 404, 422, 502, 503}


def stream_answer(question: str, hits: list[dict], history: list[dict] | None = None, meta: dict | None = None,
                  images: list[str] | None = None, _retried: bool = False):
    """Yield answer text as it arrives.

    Tries each routed model in turn; for each model tries every key (switching on limits/auth errors).
    Failover only happens before the first token, so a user never sees a half-answer from two models.
    meta receives: model, reason, key, tokens, switched (key switches), skipped (models skipped).
    """
    meta = meta if meta is not None else {}
    images = images or []
    if not settings.api_key():
        text = ("No OpenRouter key set - open Settings to add one. Best matches:\n\n"
                + "\n\n".join(f'**{h["name"]}**: {h["snippet"]}' for h in hits))
        for i in range(0, len(text), 12):
            yield text[i:i + 12]
        return
    msgs = _messages(question, hits, history)
    if images:
        msgs[-1]["content"] = [{"type": "text", "text": msgs[-1]["content"]}] + [{"type": "image_url", "image_url": {"url": u}} for u in images]
    keys = settings.candidates()
    if not keys:
        raise NoKeys()
    last, auth_fail = None, 0
    t_all = time.time()
    for choice in plan_models(question, hits, history, images):
        if time.time() - t_all > TOTAL_WAIT_S:
            break                                   # tried long enough: say so instead of leaving the person waiting minutes
        key_hits = 0
        for k in settings.candidates():
            usage = {}
            produced = False
            nothink = _NoThink()
            try:
                t0 = time.time()
                with httpx.stream("POST", URL, timeout=httpx.Timeout(10, read=FIRST_TOKEN_S + 5), headers={"Authorization": f"Bearer {k['key']}"},
                                  json={"model": choice["id"], "stream": True, "usage": {"include": True}, "messages": msgs,
                                        "max_tokens": MAX_TOKENS_RICH if needs_rich(question, hits) else MAX_TOKENS_QUICK, "temperature": 0, "top_p": 1, "seed": 7,
                                        "reasoning": {"effort": "low"}}) as r:
                    if r.status_code >= 400:
                        r.read()
                        r.raise_for_status()
                    meta.update(key=k["label"], model=choice["id"], reason=choice["reason"])
                    for line in r.iter_lines():
                        if not produced and time.time() - t0 > FIRST_TOKEN_S:
                            raise _Slow()           # a busy free model: waiting longer is slower than trying the next one
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            chunk = _json.loads(data)
                        except ValueError:
                            continue
                        usage = chunk.get("usage") or usage
                        try:
                            delta = chunk["choices"][0]["delta"].get("content")
                        except (KeyError, IndexError):
                            delta = None
                        delta = nothink.feed(delta) if delta else delta
                        if delta:
                            produced = True
                            yield delta
                tail = nothink.flush()
                if tail:
                    produced = True
                    yield tail
                settings.record(k["id"], usage.get("prompt_tokens"), usage.get("completion_tokens"))
                meta["tokens"] = (usage.get("prompt_tokens") or 0) + (usage.get("completion_tokens") or 0)
                if not produced:  # the model used its whole allowance thinking and said nothing: try the next model
                    meta["skipped"] = meta.get("skipped", 0) + 1
                    break
                return
            except (_Slow, httpx.TransportError):       # too slow, a dropped connection ("Server disconnected without sending a response"), a timeout: next model
                if produced:
                    raise
                meta["skipped"] = meta.get("skipped", 0) + 1
                break
            except httpx.HTTPStatusError as e:
                code = e.response.status_code
                last = e
                if code in MODEL_FAULT:
                    meta["skipped"] = meta.get("skipped", 0) + 1
                    break  # this model cannot answer; no point trying its other keys
                settings.record(k["id"], error=f"HTTP {code}", cooldown=COOLDOWN.get(code, 0))
                meta["switched"] = meta.get("switched", 0) + 1
                if code not in COOLDOWN:
                    raise
                key_hits += 1
                if code in (401, 403):
                    auth_fail += 1
        else:
            if key_hits and auth_fail >= key_hits and auth_fail >= len(keys):
                break  # every key was rejected: other models will not help
            meta["skipped"] = meta.get("skipped", 0) + 1  # every key limited on this model: try the next model
    limited = isinstance(last, httpx.HTTPStatusError) and last.response.status_code == 429
    if (limited or (last is None and meta.get("skipped"))) and not _retried and time.time() - t_all < TOTAL_WAIT_S - 10:
        time.sleep(6)                               # free plans limit requests per minute: a few seconds later the same request often goes through
        yield from stream_answer(question, hits, history, meta, images, _retried=True)
        return
    if last is None and meta.get("skipped"):
        raise RuntimeError("The free models returned no answer this time. Please try again in a moment.")
    raise last or NoKeys()


def complete(system: str, user: str, max_tokens: int = 1200, meta: dict | None = None, timeout: float = 120, models: int = 4) -> str:
    """One non-streaming reply for small jobs (translation, tidying a transcript, summaries). Same key pool and model failover as the chat.
    Returns "" when no key is set or no model could answer, so callers can fall back."""
    if not settings.api_key():
        return ""
    meta = meta if meta is not None else {}
    max_tokens = max(max_tokens, 1000)  # some free models spend part of the allowance on hidden reasoning and would otherwise return nothing
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    for choice in plan_models(user[:400], [], None, [])[:models]:
        for k in settings.candidates():
            try:
                r = httpx.post(URL, timeout=timeout, headers={"Authorization": f"Bearer {k['key']}"},
                               json={"model": choice["id"], "messages": msgs, "max_tokens": max_tokens, "temperature": 0, "top_p": 1, "seed": 7, "reasoning": {"effort": "low"}})
                r.raise_for_status()
                data = r.json()
                usage = data.get("usage") or {}
                settings.record(k["id"], usage.get("prompt_tokens"), usage.get("completion_tokens"))
                text = re.sub(r"<think>.*?</think>", "", (data["choices"][0]["message"].get("content") or ""), flags=re.S).strip()
                if text:
                    meta.update(model=choice["id"], tokens=(usage.get("prompt_tokens") or 0) + (usage.get("completion_tokens") or 0))
                    return text
                break  # empty answer: next model
            except httpx.HTTPStatusError as e:
                code = e.response.status_code
                if code in MODEL_FAULT:
                    break
                settings.record(k["id"], error=f"HTTP {code}", cooldown=COOLDOWN.get(code, 0))
                if code not in COOLDOWN:
                    break
            except (httpx.TransportError, KeyError, IndexError, ValueError):
                break
    return ""


def key_status(k: dict) -> dict:
    """Live account info for one key from OpenRouter (limit, remaining credit, usage)."""
    try:
        r = httpx.get(KEY_URL, headers={"Authorization": f"Bearer {k['key']}"}, timeout=10)
        r.raise_for_status()
        d = r.json()["data"]
        return {"ok": True, "limit": d.get("limit"), "remaining": d.get("limit_remaining"), "usage": d.get("usage"),
                "daily": d.get("usage_daily"), "free_tier": d.get("is_free_tier")}
    except httpx.HTTPStatusError as e:
        return {"ok": False, "error": "Token rejected" if e.response.status_code in (401, 403) else f"HTTP {e.response.status_code}"}
    except Exception as e:
        return {"ok": False, "error": f"Unreachable: {type(e).__name__}"}


_models_cache: tuple = (0.0, [])


def cached_models() -> list[dict]:
    """Model catalogue, refreshed every 10 minutes; an empty list if OpenRouter is unreachable."""
    global _models_cache
    if time.time() - _models_cache[0] > 600:
        try:
            _models_cache = (time.time(), list_models())
        except Exception:
            _models_cache = (time.time() - 540, _models_cache[1])  # retry in a minute
    return _models_cache[1]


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
        out.append({"id": m["id"], "name": m.get("name", m["id"]), "free": free, "context": m.get("context_length"),
                    "input": (m.get("architecture") or {}).get("input_modalities", ["text"])})
    return sorted(out, key=lambda x: (not x["free"], x["name"].lower()))


def describe_error(e: Exception) -> str:
    if isinstance(e, NoKeys):
        return "No OpenRouter key set - add one in Settings."
    if isinstance(e, httpx.HTTPStatusError):
        code = e.response.status_code
        if code in (401, 403):
            return "OpenRouter rejected the token(s) - check them in Settings."
        if code in (402, 429):
            return "All your keys hit their limit - add another key or wait, then try again."
        return f"OpenRouter error {code} - the chosen model may be unavailable."
    return f"Could not reach OpenRouter: {e}"
