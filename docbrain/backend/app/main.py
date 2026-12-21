"""DocBrain API. Run it from your editor's Run button (or `python app/main.py`), or start everything with `python run.py` in the docbrain folder."""
if __name__ == "__main__":  # direct run: the Run (play) button in VS Code, PyCharm, or `python backend/app/main.py` from anywhere
    import os
    import sys

    _backend = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, _backend)
    os.chdir(_backend)  # so docbrain.db, uploads/ and settings.json live in the backend folder, whatever the terminal's folder is
    _dist = os.path.join(os.path.dirname(_backend), "frontend", "dist")
    if "DOCBRAIN_STATIC" not in os.environ and os.path.isdir(_dist):
        os.environ["DOCBRAIN_STATIC"] = _dist  # a built website is served from the same port
    import uvicorn

    _host, _port = os.getenv("HOST", "127.0.0.1"), int(os.getenv("PORT", "8000"))
    print(f"\nDocBrain API on http://localhost:{_port}  (docs: /docs, MCP: /mcp)")
    print("Website: " + (f"http://localhost:{_port}" if "DOCBRAIN_STATIC" in os.environ else "not built yet. For the full app run `python run.py` in the docbrain folder (or `npm run build` in frontend).") + "\n")
    uvicorn.run("app.main:app", host=_host, port=_port)
    raise SystemExit

import json
import os
import re
import tempfile
import threading
import time

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

import shutil

from fastapi import Form, Request

from . import ai, auth, export, insights, live_stt, mcp_tools, parsers, preview, router, settings, store, topics, voice, web

MAX_MB = int(os.getenv("MAX_UPLOAD_MB", "50"))

from contextlib import asynccontextmanager


@asynccontextmanager
async def _lifespan(_app):
    async with mcp_tools.mcp.session_manager.run():  # starts the MCP endpoint's task group
        yield


app = FastAPI(title="DocBrain", lifespan=_lifespan)
app.include_router(auth.router)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])


def _demo_blocked(request: Request) -> bool:
    """DOCBRAIN_DEMO=1 (a public demo others can sign in to): nobody can read or change the API keys, change settings, or delete data."""
    if not os.getenv("DOCBRAIN_DEMO"):
        return False
    path, m = request.scope["path"], request.method
    if path.startswith("/api/keys"):
        return m != "GET" or path.endswith("/reveal")
    if path == "/api/settings":
        return m == "PUT"
    return m == "DELETE" and path.startswith(("/api/documents", "/api/folders", "/api/memory", "/api/activity"))


@app.middleware("http")
async def require_password(request: Request, call_next):
    """Optional sign-in for a public server (see app/auth.py). Unset DOCBRAIN_PASSWORD = open, for local use."""
    path = request.scope["path"]
    if path == "/mcp":
        request.scope["path"] = path = "/mcp/"  # one canonical path for MCP clients, no redirect
    if path.startswith("/mcp") and not settings.mcp_on():
        return Response("The MCP endpoint is switched off in DocBrain settings.", status_code=403)
    if not auth.is_authorized(request) and not any(path.startswith(x) for x in auth.OPEN_PATHS):
        return auth.reject(request)
    if _demo_blocked(request):
        return JSONResponse({"detail": "This is disabled in the public demo."}, status_code=403)
    return await call_next(request)


class ChatIn(BaseModel):
    title: str = "New chat"
    updated: float = 0
    msgs: list = []


@app.get("/api/chats")
def chats_get():
    """Conversations are stored here, so every signed-in user sees the same history."""
    return store.chats_list()


@app.put("/api/chats/{cid}")
def chat_save(cid: str, body: ChatIn):
    store.chat_put(cid, body.title, body.updated or time.time() * 1000, body.msgs)
    return {"ok": True}


@app.delete("/api/chats/{cid}")
def chat_remove(cid: str):
    store.chat_delete(cid)
    return {"ok": True}


@app.delete("/api/chats")
def chats_clear():
    store.chat_delete(None)
    return {"ok": True}


def ingest(path: str, name: str, folder_id: int | None = None, text: str | None = None) -> dict:
    kind = os.path.splitext(name)[1].lower().lstrip(".")
    text = text if text is not None else parsers.extract_text(path)
    if not text.strip():
        raise parsers.UnsupportedFile("No readable text found in file")
    did = store.add_doc(name, kind, text, folder_id)
    if settings.tracking_on():
        store.ev_add("upload", name)
    os.makedirs(store.upload_dir(), exist_ok=True)  # keep the original: viewer, download, vision models
    shutil.copyfile(path, store.original_path(did, kind))
    return {"id": did, "name": name, "chars": len(text), "folder_id": folder_id}


@app.post("/api/upload")
def upload(file: UploadFile = File(...), folder_id: int | None = Form(None)):
    if folder_id is not None and not store.folder_exists(folder_id):
        raise HTTPException(404, "Folder not found")
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in parsers.SUPPORTED:
        raise HTTPException(415, f"Unsupported type {ext}")
    size = 0
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as t:
        while chunk := file.file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_MB * 1024 * 1024:
                t.close(); os.unlink(t.name)
                raise HTTPException(413, f"File too large (limit {MAX_MB} MB)")
            t.write(chunk)
    try:
        return ingest(t.name, file.filename, folder_id)
    except parsers.UnsupportedFile as e:
        raise HTTPException(422, str(e))
    finally:
        os.unlink(t.name)


@app.get("/api/documents")
def documents():
    return store.list_docs()


@app.delete("/api/documents/{doc_id}")
def remove(doc_id: int):
    store.delete_doc(doc_id)
    return {"ok": True}


class FolderIn(BaseModel):
    name: str
    parent_id: int | None = None


class FolderPatch(BaseModel):
    name: str | None = None
    parent_id: int | None = None
    move_to_root: bool = False


class DocPatch(BaseModel):
    folder_id: int | None = None


@app.get("/api/folders")
def folders():
    return store.list_folders()


@app.post("/api/folders")
def create_folder(body: FolderIn):
    name = body.name.strip()
    if not name:
        raise HTTPException(422, "Folder name is required")
    if body.parent_id is not None and not store.folder_exists(body.parent_id):
        raise HTTPException(404, "Parent folder not found")
    return {"id": store.add_folder(name, body.parent_id), "name": name, "parent_id": body.parent_id}


@app.patch("/api/folders/{fid}")
def patch_folder(fid: int, body: FolderPatch):
    if not store.folder_exists(fid):
        raise HTTPException(404, "Folder not found")
    if body.name is not None and not body.name.strip():
        raise HTTPException(422, "Folder name is required")
    if body.parent_id is not None or body.move_to_root:
        if body.parent_id is not None and (body.parent_id in store.descendants(fid) or not store.folder_exists(body.parent_id)):
            raise HTTPException(422, "A folder cannot be moved into itself or its own subfolders")
        store.update_folder(fid, body.name and body.name.strip(), None if body.move_to_root else body.parent_id)
    else:
        store.update_folder(fid, body.name and body.name.strip())
    return {"ok": True}


@app.delete("/api/folders/{fid}")
def remove_folder(fid: int):
    store.delete_folder(fid)
    return {"ok": True}


@app.patch("/api/documents/{doc_id}")
def patch_doc(doc_id: int, body: DocPatch):
    if not store.get_doc(doc_id):
        raise HTTPException(404, "Not found")
    if body.folder_id is not None and not store.folder_exists(body.folder_id):
        raise HTTPException(404, "Folder not found")
    store.move_doc(doc_id, body.folder_id)
    return {"ok": True}


@app.post("/api/documents/{doc_id}/copy")
def copy_doc(doc_id: int, body: DocPatch):
    if not store.get_doc(doc_id):
        raise HTTPException(404, "Not found")
    if body.folder_id is not None and not store.folder_exists(body.folder_id):
        raise HTTPException(404, "Folder not found")
    return {"id": store.copy_doc(doc_id, body.folder_id)}


def _scope(folder_id: int | None, doc_id: int | None = None, folder_ids: list[int] | None = None, doc_ids: list[int] | None = None):
    """None = all documents; otherwise the union of every chosen file and everything inside every chosen folder."""
    fs = list(folder_ids or []) + ([folder_id] if folder_id is not None else [])
    ds = list(doc_ids or []) + ([doc_id] if doc_id is not None else [])
    if not fs and not ds:
        return None
    ids: set[int] = {d for d in ds if store.get_doc(d)}
    for f in fs:
        ids.update(store.doc_ids_in(f))
    return sorted(ids)


@app.get("/api/search")
def search(q: str, limit: int = 5, folder_id: int | None = None):
    return [{k: v for k, v in h.items() if k != "text"} for h in store.search(q, limit, _scope(folder_id))]


class Ask(BaseModel):
    question: str
    history: list[dict] = []
    folder_id: int | None = None
    doc_id: int | None = None
    folder_ids: list[int] = []
    doc_ids: list[int] = []
    web: bool = False  # the user switched web search on (it also turns on when the question asks for it)


@app.post("/api/ask")
def ask(body: Ask):
    try:
        return ai.answer(body.question, store.search(body.question, 5, _scope(body.folder_id, body.doc_id, body.folder_ids, body.doc_ids)), body.history)
    except Exception as e:
        raise HTTPException(502, ai.describe_error(e))


@app.get("/api/documents/{doc_id}/insights")
def doc_insights(doc_id: int):
    """Instant, offline insights (keywords, table stats, preview)."""
    doc = store.get_doc(doc_id)
    if not doc:
        raise HTTPException(404, "Not found")
    return insights.build(doc)


@app.get("/api/documents/{doc_id}/summary")
def doc_summary(doc_id: int):
    """Slower AI summary, fetched separately so the dashboard never waits on the model."""
    doc = store.get_doc(doc_id)
    if not doc:
        raise HTTPException(404, "Not found")
    try:
        return {"ai_summary": ai.summarize(doc["text"]), "ai_error": None}
    except Exception as e:  # bad token / limits / network: the dashboard keeps working
        return {"ai_summary": None, "ai_error": ai.describe_error(e)}


class KeyIn(BaseModel):
    key: str
    label: str = ""


class KeyPatch(BaseModel):
    enabled: bool | None = None
    label: str | None = None


class SettingsIn(BaseModel):
    model: str | None = None
    model_mode: str | None = None
    prefer_free: bool | None = None
    token_budget: int | None = Field(None, ge=0, le=10**12)
    memory: bool | None = None
    tracking: bool | None = None
    mcp_enabled: bool | None = None


@app.get("/api/settings")
def get_settings():
    return settings.public()


@app.put("/api/settings")
def put_settings(body: SettingsIn):
    if body.model and body.model.strip():
        settings.set_model(body.model.strip())
    settings.set_prefs(body.model_mode, body.prefer_free, body.token_budget, body.memory, body.tracking, body.mcp_enabled)
    return settings.public()


@app.get("/api/mcp/info")
def mcp_info():
    tools = [{"name": t.name, "description": (t.description or "").split("\n")[0]} for t in mcp_tools.mcp._tool_manager.list_tools()]
    return {"enabled": settings.mcp_on(), "path": "/mcp", "password_required": bool(os.getenv("DOCBRAIN_PASSWORD")), "tools": tools}


@app.get("/api/activity")
def activity():
    return {"tracking": settings.tracking_on(), "summary": store.ev_summary(), "recent": store.ev_recent(40)}


@app.delete("/api/activity")
def activity_clear():
    store.ev_clear()
    return {"ok": True}


@app.get("/api/memory")
def memory_list():
    import json
    return [{**m, "sources": json.loads(m["sources"] or "[]")} for m in store.mem_list()]


@app.delete("/api/memory/{mid}")
def memory_delete(mid: int):
    store.mem_delete(mid)
    return {"ok": True}


@app.delete("/api/memory")
def memory_clear():
    store.mem_delete(None)
    return {"ok": True}


def _remember(question: str, answer: str, cited: list[str], web_names: list[str]):
    """After a grounded answer, keep a compact note so later chats can build on it."""
    if not settings.memory_on() or len(answer) < 80 or "couldn't find anything" in answer:
        return
    srcs = [n for n in dict.fromkeys(cited + web_names) if n != MEMORY_NAME]
    if not srcs:
        return  # general chat / greetings: nothing worth remembering
    note = re.sub(r"```(?:kpi|chart|mermaid|file:[^\n]*)\n.*?```", "", answer, flags=re.S)
    note = re.sub(r"\n{3,}", "\n\n", note).strip()[:900]
    store.mem_add(question[:300], note, srcs, "web" if web_names else "documents")


MEMORY_NAME = "chat-memory.md"


@app.post("/api/keys")
def add_key(body: KeyIn):
    if len(body.key.strip()) < 8:
        raise HTTPException(422, "That does not look like an API token.")
    settings.add_key(body.label, body.key)
    return settings.public()


@app.get("/api/keys/{kid}/reveal")
def reveal_key(kid: str):
    """Full key, for the Show button in Settings. Only reachable from this computer (CORS allows just the local UI) and never cached."""
    k = next((k for k in settings.all_keys() if k["id"] == kid), None)
    if not k:
        raise HTTPException(404, "Key not found")
    return Response(json.dumps({"key": k["key"]}), media_type="application/json", headers={"Cache-Control": "no-store"})


@app.patch("/api/keys/{kid}")
def patch_key(kid: str, body: KeyPatch):
    settings.update_key(kid, body.enabled, body.label)
    return settings.public()


@app.delete("/api/keys/{kid}")
def delete_key(kid: str):
    settings.remove_key(kid)
    return settings.public()


_status_cache: dict = {}


@app.get("/api/usage")
def usage():
    """Per-key token counters (local, exact) plus live balance from OpenRouter (cached 4 s)."""
    import time
    from concurrent.futures import ThreadPoolExecutor
    u, now = settings.usage(), time.time()
    keys = [k for k in settings.all_keys()]

    def remote(k):
        c = _status_cache.get(k["id"])
        if not c or now - c[0] > 4 or c[2] != k["key"]:
            c = (now, ai.key_status(k), k["key"]); _status_cache[k["id"]] = c
        return c[1]

    with ThreadPoolExecutor(max_workers=4) as ex:
        remotes = list(ex.map(remote, keys)) if keys else []
    out = []
    for k, rm in zip(keys, remotes):
        s = u.get(k["id"], {})
        out.append({"id": k["id"], "label": k["label"], "enabled": k["enabled"],
                    "requests": s.get("requests", 0), "prompt_tokens": s.get("prompt_tokens", 0),
                    "completion_tokens": s.get("completion_tokens", 0), "errors": s.get("errors", 0),
                    "last_error": s.get("last_error"), "exhausted": s.get("exhausted_until", 0) > now, "remote": rm})
    return {"keys": out, "total_tokens": sum(x["prompt_tokens"] + x["completion_tokens"] for x in out), "at": now,
            "token_budget": settings.token_budget()}


@app.post("/api/usage/reset")
def usage_reset():
    settings.reset_usage()
    return {"ok": True}


@app.get("/api/models")
def models():
    try:
        return ai.list_models()
    except Exception as e:
        raise HTTPException(502, f"Could not load models from OpenRouter: {e}")


def _images_for(question: str, hits: list[dict], scope: list[int] | None) -> list[str]:
    """Original images worth showing a vision model: image files that matched, or recent ones if the user asks about images."""
    docs = {h["doc_id"]: h for h in hits if h.get("kind") in store.IMAGE_KINDS}
    if router.wants_images(question):
        for d in store.recent_images(3, scope):
            docs.setdefault(d["id"], {"doc_id": d["id"], "kind": d["kind"]})
    if scope is not None and len(scope) <= 3:  # the user pointed at specific files (e.g. just attached an image): show those images to the model
        for did in scope:
            d = store.get_doc(did)
            if d and d["kind"] in store.IMAGE_KINDS:
                docs.setdefault(did, {"doc_id": did, "kind": d["kind"]})
    out = []
    for did, h in list(docs.items())[:3]:
        p = store.image_path(did, h["kind"])
        if os.path.exists(p) and (uri := ai.shrink_image(p)):
            out.append(uri)
    return out


FOLLOW_UP = re.compile(r"^(it|that|this|they|those|these|and|also|what about|how about|so|then|yes|no|ok|okay)\b", re.I)


RETRY = re.compile(r"^\W*(please\s+)?(try|ask|answer|do it|send it|retry)\s*(it\s*)?(again|once more)\W*$|^\W*(retry|again)\W*$|^\W*(ફરીથી\s*પ્રયત્ન\s*કરો|ફરી\s*પ્રયત્ન\s*કરો|ફરીથી\s*પૂછો|फिर\s*से\s*कोशिश\s*करो|दोबारा\s*कोशिश\s*करो|फिर\s*से\s*पूछो|पुन्हा\s*प्रयत्न\s*करा)\W*$", re.I)


def _retrieval_query(question: str, history: list[dict]) -> str:
    """Short follow-ups ('it is hari krishna') are searched together with the previous question so context is not lost."""
    prev = next((m["content"] for m in reversed(history or []) if m.get("role") == "user" and m.get("content")), "")
    if prev and (len(question.split()) <= 6 or FOLLOW_UP.match(question.strip())) and topics.check(prev)["docs"]:      # (only when the earlier question was about the files: "call you Moja" must not leak into the next search)
        return f"{prev[:300]} {question}"
    return question


@app.post("/api/ask/stream")
def ask_stream(body: Ask):
    """Server-sent events: one `sources` event, many `token` events, then `done` (or `error`)."""
    import json

    scope = _scope(body.folder_id, body.doc_id, body.folder_ids, body.doc_ids)
    if RETRY.match(body.question.strip()):          # "try again" after an error asks the earlier question again, not a new one
        prev_q = next((m["content"] for m in reversed(body.history or []) if m.get("role") == "user" and m.get("content") and not RETRY.match(str(m["content"]).strip())), "")
        if prev_q:
            body.question = str(prev_q)
    # A question in Hindi or Gujarati over English documents: search with an English translation of it as well as the original words.
    script = "hi" if re.search(r"[\u0900-\u097F]", body.question) else "gu" if re.search(r"[\u0A80-\u0AFF]", body.question) else None
    q_en = ""
    if script and not ai.is_general(body.question):       # (a greeting or a question about DocBrain itself needs no translation) offline translation first (no key, no daily limit, English words in mixed speech restored); the AI model only if that is unavailable
        try:
            q_en = live_stt.translate([body.question], script)[0]
        except Exception:
            q_en = ai.complete("Translate the user's question into English. Reply with the translation only, nothing else.", body.question, max_tokens=600, timeout=25, models=3) if settings.api_key() else ""
    q_en = q_en.strip().strip('"')[:300]
    query = _retrieval_query(f"{q_en} {body.question}" if q_en else body.question, body.history)
    about_me = ai.is_general(body.question, q_en) and not body.doc_id and not body.doc_ids        # a greeting, or a question about DocBrain itself: just answer, do not go through the files
    gate = {"docs": True, "memory": True, "terms": [], "why": ""} if (about_me or scope is not None) else topics.check(body.question, q_en, query if query != body.question else "")
    if script and not q_en and not about_me:       # the question is in Hindi or Gujarati and could not be translated: it cannot be judged, so search as before
        gate = {"docs": True, "memory": True, "terms": [], "why": ""}
    general = about_me or (scope is None and not gate["docs"])     # nothing in the question points at the files or the memory: answer like a general AI assistant, no search at all
    hits = [] if general else (store.search(query, 5, scope) or (store.sample(scope, 4) if scope else []))  # explicit choice of files = use them even without a word match
    vh = [] if general else store.voice_hits(f"{q_en} {body.question}", scope)   # sentiment, emotion or tone of conversations = the analysed recordings
    if vh:
        hits = vh + [h for h in hits if h["doc_id"] not in {v["doc_id"] for v in vh}][:max(0, 6 - len(vh))]
    fixes = store.understand(query)[1]
    rl = ai.reply_language(body.question)
    asked = body.question + (f"\n(Reply in {rl}.)" if rl else "") + (f"\n(Possible spelling variants, use only if they fit the excerpts: {', '.join(f'{a} -> {b}' for a, b in fixes.items())})" if fixes else "")
    mem_hits: list[dict] = []
    if scope is None and settings.memory_on() and not about_me and gate["memory"]:  # (only when the question touches what was learned before, or asks for the memory) earlier answers help with related questions, but not when the user limited the files
        import datetime
        me = store._norm_topic(query)
        for m in store.mem_search(query, 3):
            if m["topic"] != me:
                day = datetime.date.fromtimestamp(m["created"]).isoformat()
                mem_hits.append({"doc_id": None, "name": MEMORY_NAME, "kind": "memory", "snippet": m["fact"][:160],
                                 "text": f"(DocBrain's note from {day}, learned from {m['origin']}; may be outdated)\nQ: {m['topic']}\n{m['fact']}"})
        mem_hits = mem_hits[:2]
        hits = hits[:4] + mem_hits
    use_web = (body.web or web.wants_web(body.question)) and not about_me
    web_hits: list[dict] = []
    if use_web:
        web_hits = web.as_hits(web.search(web.clean_query(query)))
        hits = [h for h in hits if h["kind"] != "memory"][:3] + mem_hits + web_hits  # a few document excerpts first, then memory, then what the web says
    images = [] if general else _images_for(query, hits, scope)

    def gen():
        import time as _t
        t_start = _t.time()
        ev = lambda o: f"data: {json.dumps(o)}\n\n"
        yield ev({"type": "sources", "sources": sorted({h["name"] for h in hits})})
        step = lambda title, detail="": ev({"type": "step", "title": title, "detail": detail})
        terms, fx = store.understand(query)
        if q_en:
            yield step("Translating your question", f"{"Hindi or Marathi" if script == "hi" else voice.LANG_NAMES.get(script, script)} to English: {q_en}")
        if general:
            yield step("Answering directly", "This is about me or a general question, so I did not search your files" if about_me else "Nothing in your question points at your files or my memory, so I answer like a general AI assistant. Ask me to search your documents or memory whenever you want")
        elif gate.get("terms") and scope is None:
            yield step("Matching your files", gate.get("why", ""))
        yield step("Understanding your question", ("Key words: " + ", ".join(terms[:8]) if terms else "No specific key words") + (f". Fixed spelling: {', '.join(f'{a} \u2192 {b}' for a, b in fx.items())}" if fx else ""))
        n_docs = len([d for d in store.list_docs() if scope is None or d["id"] in scope])
        if not general:
            yield step("Searching your documents", f"{n_docs} file{'s' if n_docs != 1 else ''}" + (" (all documents)" if scope is None else " in the scope you chose"))
        if script and not q_en and not hits and not general:   # the translation did not come back: say so rather than guess
            yield step("Could not translate your question", "The AI service did not reply (busy, or at its daily limit), so the English documents could not be searched")
            msg = {"hi": "अभी आपके सवाल का अनुवाद नहीं हो सका, इसलिए अंग्रेज़ी दस्तावेज़ों में खोज नहीं हो पाई। कृपया थोड़ी देर बाद फिर कोशिश करें या अंग्रेज़ी में पूछें।",
                   "gu": "હમણાં તમારા પ્રશ્નનો અનુવાદ થઈ શક્યો નહીં, તેથી અંગ્રેજી દસ્તાવેજોમાં શોધ થઈ શકી નહીં. કૃપા કરીને થોડી વાર પછી ફરી પ્રયત્ન કરો અથવા અંગ્રેજીમાં પૂછો."}[script]
            yield ev({"type": "token", "text": msg})
            yield ev({"type": "done", "model": None, "reason": None, "key": None, "tokens": 0, "switched": 0, "skipped": 0, "images": 0, "cited": []})
            return
        if not hits and not general and not use_web:
            yield step("No matching passages", "Nothing in your files matches, so I will answer as a general assistant")
        if mem_hits:
            yield step("Checking my memory", f"{len(mem_hits)} earlier note{'s' if len(mem_hits) > 1 else ''} on related questions")
        if use_web:
            yield step("Searching the web", (f"{len(web_hits)} result{'s' if len(web_hits) != 1 else ''}: " + ", ".join(dict.fromkeys(h["name"] for h in web_hits))) if web_hits else "No web results came back; using your documents only")
        if hits:
            by: dict = {}
            for h in hits:
                by[h["name"]] = by.get(h["name"], 0) + 1
            yield step("Reading the best matches", ", ".join(f"{n} ({c} part{'s' if c > 1 else ''})" for n, c in by.items()))
            yield step("Writing the answer", "Numbers, tables and charts are built only from what these sources say")
        meta: dict = {}
        try:
            text = ""
            try:
                if about_me and not settings.api_key():
                    raise ai.NoKeys()
                for piece in ai.stream_answer(asked, hits, body.history, meta, images):
                    text += piece
                    yield ev({"type": "token", "text": piece})
            except Exception:
                if not about_me or text:      # a question about DocBrain itself still gets its answer when no AI model can be reached
                    raise
                text = ai.offline_general(body.question)
                yield step("The AI service is busy", "Answering from what DocBrain knows about itself")
                for i in range(0, len(text), 14):
                    yield ev({"type": "token", "text": text[i:i + 14]})
            cited = sorted({h["name"] for h in hits if h["name"] in text})
            if settings.tracking_on():
                store.ev_add("ask", body.question, meta.get("tokens") or 0, int((_t.time() - t_start) * 1000))
                if web_hits: store.ev_add("web", web.clean_query(query))
            _remember(query, text, [c for c in cited if c != MEMORY_NAME], [h["name"] for h in web_hits if h["name"] in text])
            yield ev({"type": "done", "cited": cited, "model": meta.get("model"), "reason": meta.get("reason"), "key": meta.get("key"),
                      "tokens": meta.get("tokens"), "switched": meta.get("switched", 0), "skipped": meta.get("skipped", 0),
                      "images": len(images), "web": [{"name": h["name"], "url": h["url"], "title": h["title"]} for h in web_hits if h["name"] in text]})
        except Exception as e:
            yield ev({"type": "error", "message": ai.describe_error(e)})

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


class ExportIn(BaseModel):
    format: str
    content: str
    filename: str = "docbrain-export"


@app.post("/api/export")
def export_file(body: ExportIn):
    if body.format not in export.MIME:
        raise HTTPException(400, f"Unsupported format {body.format}")
    name = "".join(c for c in body.filename if c.isalnum() or c in "-_ ")[:60].strip() or "docbrain-export"
    return Response(export.build(body.format, body.content), media_type=export.MIME[body.format],
                    headers={"Content-Disposition": f'attachment; filename="{name}.{body.format}"'})


AUDIO_VIDEO = {"mp3", "wav", "m4a", "ogg", "webm", "flac", "aac", "mp4", "mov", "mkv", "avi"}


@app.post("/api/voice/jobs")
def voice_start(file: UploadFile | None = File(None), doc_id: int | None = Form(None), language: str = Form("auto"), accuracy: str = Form("high"),
                translate: bool = Form(True), save: bool = Form(True), folder_id: int | None = Form(None)):
    """Analyse a recording (an upload, or one already in the library): transcript in its own language, English translation, tone of voice, emotion
    and sentiment, summary. Runs in the background; poll GET /api/voice/jobs/{id}."""
    lang = language if language == "auto" or (language.isalpha() and len(language) <= 3) else "auto"
    acc = voice.level_of(accuracy)
    if doc_id is not None:
        d = store.get_doc(doc_id)
        path = store.original_path(doc_id, d["kind"]) if d else ""
        if not d or d["kind"] not in AUDIO_VIDEO or not os.path.exists(path):
            raise HTTPException(404, "That file is not an audio or video recording in the library.")
        if settings.tracking_on():
            store.ev_add("voice", d["name"])
        return {"job_id": voice.start_job(path, d["name"], language=lang, accuracy=acc, translate=translate,
                                          on_done=lambda rep: (store.voice_save(doc_id, rep), {**rep, "doc_id": doc_id})[1])}
    if file is None:
        raise HTTPException(422, "Send a recording or a doc_id.")
    ext = os.path.splitext(file.filename or "")[1].lower() or ".webm"
    if ext.lstrip(".") not in AUDIO_VIDEO:
        raise HTTPException(415, "Please send an audio or video file (mp3, wav, m4a, webm, mp4...).")
    data = file.file.read(MAX_MB * 1024 * 1024 + 1)
    if len(data) > MAX_MB * 1024 * 1024:
        raise HTTPException(413, f"Recording too large (limit {MAX_MB} MB)")
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as t:
        t.write(data)
    name = file.filename or f"recording{ext}"
    if re.fullmatch(r"(?i)(recording|audio|voice|rec)[ _-]?\d*\.\w+", name):     # a generic name: add the date and time so recordings can be told apart
        import datetime
        name = datetime.datetime.now().strftime("recording_%Y%m%d_%H%M%S") + ext
    if settings.tracking_on():
        store.ev_add("voice", name)

    def done(rep: dict) -> dict:
        if save:   # keep it in the library: searchable text (transcript, translation, tone) plus the original audio
            fid = folder_id if folder_id is not None and store.folder_exists(folder_id) else None
            info = ingest(t.name, name, fid, text=voice.report_markdown(rep))
            store.voice_save(info["id"], rep)
            rep = {**rep, "doc_id": info["id"]}
        return rep
    return {"job_id": voice.start_job(t.name, name, language=lang, accuracy=acc, translate=translate, on_done=done, cleanup=t.name)}


@app.get("/api/voice/jobs/{job_id}")
def voice_status(job_id: str):
    j = voice.JOBS.get(job_id)
    if not j:
        raise HTTPException(404, "Unknown or expired job.")
    out = {k: v for k, v in j.items() if k not in ("created", "started")}
    out["elapsed"] = round(time.time() - j.get("started", time.time()), 1)
    if j["status"] == "running":
        out["model_status"] = dict(live_stt.batch.status)      # download or load progress, even while the job waits for the model
    return out


def _models_cached(names: list[str]) -> bool:
    """Are these speech models already on disk? (huggingface_hub only: ctranslate2 must not be imported in the API process.)"""
    from . import stt_models
    from huggingface_hub import snapshot_download
    for n in names:
        repo = stt_models.SPECS[n][0] if n in stt_models.SPECS else f"Systran/faster-whisper-{n}"
        if repo.startswith("http"):
            continue
        try:
            snapshot_download(repo, allow_patterns=["config.json", "model.bin"], local_files_only=True)
        except Exception:
            return False
    return True


@app.post("/api/voice/warmup")
def voice_warmup(language: str = Form("auto"), accuracy: str = Form("high")):
    """Called when the Voice Lab opens or the options change: downloads (first time only) and loads the models this language needs in the background,
    so the first analysis starts at once. Gujarati, Hindi and Marathi each have their own speech model, plus the translation model."""
    acc = voice.level_of(accuracy)
    langs = ["gu", "hi"] if language == "auto" else [language]
    need = ["small"] + [voice.model_that_fits(x, acc)[0] for x in langs]       # only models that fit in the free memory
    if language == "en":
        need = [voice.model_that_fits("en", acc)[0]]
    cached = _models_cached(need)
    def go():
        for n in need:
            try: live_stt.preload(n)
            except Exception: pass
        if language != "en":
            try: live_stt.batch.call({"preload": "translation"})
            except Exception: pass
    threading.Thread(target=go, daemon=True).start()
    return {"model": need[-1], "models": need, "cached": cached}


@app.get("/api/documents/{doc_id}/voice")
def voice_report(doc_id: int):
    r = store.voice_get(doc_id)
    if not r:
        raise HTTPException(404, "No voice analysis for this file yet.")
    return r


@app.post("/api/transcribe/warmup")
def transcribe_warmup():
    """Called when the mic is tapped so the speech model is already loaded when the first chunk arrives."""
    live_stt.warm_up()
    return {"ok": True}


@app.post("/api/transcribe")
def transcribe(file: UploadFile = File(...), language: str | None = None, final: bool = False, auto: bool = False, hint: str | None = None, sticky: bool = False):
    """Speech-to-text for the chat microphone (not stored). Accepts browser recordings (webm/ogg/mp4/wav).
    `language`: hi, gu, en... skips detection; Hindi and Gujarati text comes back in its own script."""
    ext = os.path.splitext(file.filename or "")[1].lower() or ".webm"
    data = file.file.read(MAX_MB * 1024 * 1024 + 1)
    if len(data) > MAX_MB * 1024 * 1024:
        raise HTTPException(413, f"Recording too large (limit {MAX_MB} MB)")
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as t:
        t.write(data)
    wav = None; poor = False
    try:
        lang = language if language and language.isalpha() and len(language) <= 3 else None
        src = t.name
        try:                                                  # quiet microphones and hum: give the model a cleaned copy (if that fails, use the original)
            wav, q = voice.conditioned_copy(t.name); src = wav; poor = bool(q.get("poor"))
            if q["silent"]:
                return {"text": "", "language": lang or "", "silent": True}
        except Exception:
            pass
        if lang and not auto:
            text = live_stt.transcribe(src, language=lang, final=final).strip()
            return {"text": voice.fix_script(text, lang), "language": lang, **({"poor": True} if poor and not text else {})}
        text, found = live_stt.transcribe_auto(src, final=final, **({"hint": hint, "sticky": sticky} if hint in ("gu", "hi") else {}), **({"careful": True} if poor else {}))       # language not chosen: it is found from the audio, and the client keeps it for the next sentences
        text = text.strip()
        return {"text": voice.fix_script(text, found), "language": found, **({"poor": True} if poor and not text else {})}
    except Exception as e:
        raise HTTPException(422, f"Could not read the recording: {e}")
    finally:
        os.unlink(t.name)
        if wav:
            try: os.unlink(wav)
            except OSError: pass


@app.post("/api/transcribe/refine")
def transcribe_refine(file: UploadFile = File(...), language: str = "gu"):
    """The accurate second reading of a dictation that was already shown quickly (see live_stt.refine). Slower; the browser swaps it in when it arrives."""
    if language not in ("gu", "hi", "mr"):
        raise HTTPException(422, "Unsupported language")
    ext = os.path.splitext(file.filename or "")[1].lower() or ".wav"
    data = file.file.read(MAX_MB * 1024 * 1024 + 1)
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as t:
        t.write(data)
    wav = None
    try:
        src = t.name
        try:
            wav, q = voice.conditioned_copy(t.name); src = wav
            if q["silent"]:
                return {"text": "", "language": language}
        except Exception:
            pass
        got = live_stt.refine(src, language)
        if not got:
            return {"text": "", "language": language, "model": None}
        return {"text": voice.fix_script(got[0].strip(), language), "language": language, "model": got[1]}
    except Exception as e:
        raise HTTPException(422, f"Could not refine the recording: {e}")
    finally:
        os.unlink(t.name)
        if wav:
            try: os.unlink(wav)
            except OSError: pass


import mimetypes

mimetypes.add_type("audio/mp4", ".m4a"); mimetypes.add_type("video/quicktime", ".mov"); mimetypes.add_type("text/tab-separated-values", ".tsv")


@app.get("/api/documents/{doc_id}/preview")
def doc_preview(doc_id: int):
    doc = store.get_doc(doc_id)
    if not doc:
        raise HTTPException(404, "Not found")
    p = store.original_path(doc_id, doc["kind"])
    return preview.build(doc, p if os.path.exists(p) else None)


@app.get("/api/documents/{doc_id}/file")
def doc_file(doc_id: int, request: Request, download: bool = False):
    """The original upload. Served inline so PDFs, images, audio and video play in the browser."""
    doc = store.get_doc(doc_id)
    p = doc and store.original_path(doc_id, doc["kind"])
    if not doc or not os.path.exists(p):
        raise HTTPException(404, "Original file is not available (it was uploaded before previews existed). Re-upload it to enable.")
    mime = mimetypes.guess_type(doc["name"])[0] or "application/octet-stream"
    disp = "attachment" if download else "inline"
    safe = doc["name"].encode("ascii", "replace").decode().replace('"', "")
    headers = {"X-Content-Type-Options": "nosniff", "Accept-Ranges": "bytes", "Content-Disposition": f'{disp}; filename="{safe}"'}
    rng = request.headers.get("range")
    size = os.path.getsize(p)
    if rng and (m := re.match(r"bytes=(\d*)-(\d*)$", rng.strip())) and (m.group(1) or m.group(2)):
        # partial content so audio/video can seek
        start = int(m.group(1)) if m.group(1) else max(0, size - int(m.group(2)))
        end = min(int(m.group(2)), size - 1) if m.group(1) and m.group(2) else size - 1
        if start >= size or start > end:
            return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})
        with open(p, "rb") as f:
            f.seek(start); data = f.read(end - start + 1)
        return Response(data, status_code=206, media_type=mime, headers={**headers, "Content-Range": f"bytes {start}-{end}/{size}"})
    return FileResponse(p, media_type=mime, headers=headers)


app.mount("/mcp", mcp_tools.mcp.streamable_http_app())  # remote MCP endpoint (same password as the site)

# Serve the built web app from the same server (used by the Docker image; absent in local dev where Vite serves it).
_STATIC = os.getenv("DOCBRAIN_STATIC", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static"))
if os.path.isdir(_STATIC):
    from fastapi.staticfiles import StaticFiles
    class _Web(StaticFiles):
        """The page itself (index.html) is never cached, so a browser picks up a new version right after a deploy instead of asking for old, removed files."""
        async def get_response(self, path, scope):
            r = await super().get_response(path, scope)
            if path in ("", ".", "index.html") or r.headers.get("content-type", "").startswith("text/html"):
                r.headers["Cache-Control"] = "no-cache, must-revalidate"
            return r
    app.mount("/", _Web(directory=_STATIC, html=True), name="web")
