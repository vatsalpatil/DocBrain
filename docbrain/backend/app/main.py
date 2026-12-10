import os
import tempfile

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from . import ai, insights, parsers, settings, store

MAX_MB = int(os.getenv("MAX_UPLOAD_MB", "50"))

app = FastAPI(title="DocBrain")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])


def ingest(path: str, name: str) -> dict:
    kind = os.path.splitext(name)[1].lower().lstrip(".")
    text = parsers.extract_text(path)
    if not text.strip():
        raise parsers.UnsupportedFile("No readable text found in file")
    return {"id": store.add_doc(name, kind, text), "name": name, "chars": len(text)}


@app.post("/api/upload")
def upload(file: UploadFile = File(...)):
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
        return ingest(t.name, file.filename)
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


@app.get("/api/search")
def search(q: str, limit: int = 5):
    return [{k: v for k, v in h.items() if k != "text"} for h in store.search(q, limit)]


class Ask(BaseModel):
    question: str


@app.post("/api/ask")
def ask(body: Ask):
    try:
        return ai.answer(body.question, store.search(body.question, 5))
    except Exception as e:
        raise HTTPException(502, ai.describe_error(e))


@app.get("/api/documents/{doc_id}/insights")
def doc_insights(doc_id: int):
    doc = store.get_doc(doc_id)
    if not doc:
        raise HTTPException(404, "Not found")
    out = insights.build(doc)
    try:
        out["ai_summary"] = ai.summarize(doc["text"])
    except Exception as e:  # bad token / network: keep the dashboard working
        out["ai_summary"] = None
        out["ai_error"] = ai.describe_error(e)
    return out


class SettingsIn(BaseModel):
    openrouter_key: str | None = None
    model: str | None = None


@app.get("/api/settings")
def get_settings():
    return settings.public()


@app.put("/api/settings")
def put_settings(body: SettingsIn):
    settings.save(openrouter_key=body.openrouter_key.strip() if body.openrouter_key is not None else None,
                  model=body.model.strip() if body.model else None)
    return settings.public()


@app.get("/api/models")
def models():
    try:
        return ai.list_models()
    except Exception as e:
        raise HTTPException(502, f"Could not load models from OpenRouter: {e}")
