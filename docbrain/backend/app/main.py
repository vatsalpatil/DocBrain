import os
import tempfile

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

from . import ai, export, insights, parsers, settings, store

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
    history: list[dict] = []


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


@app.post("/api/ask/stream")
def ask_stream(body: Ask):
    """Server-sent events: one `sources` event, many `token` events, then `done` (or `error`)."""
    import json

    hits = store.search(body.question, 5)

    def gen():
        ev = lambda o: f"data: {json.dumps(o)}\n\n"
        yield ev({"type": "sources", "sources": sorted({h["name"] for h in hits})})
        try:
            for piece in ai.stream_answer(body.question, hits, body.history):
                yield ev({"type": "token", "text": piece})
            yield ev({"type": "done", "model": settings.model() if settings.api_key() else None})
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


@app.post("/api/transcribe")
def transcribe(file: UploadFile = File(...)):
    """Speech-to-text for the chat microphone (not stored). Accepts browser recordings (webm/ogg/mp4/wav)."""
    ext = os.path.splitext(file.filename or "")[1].lower() or ".webm"
    data = file.file.read(MAX_MB * 1024 * 1024 + 1)
    if len(data) > MAX_MB * 1024 * 1024:
        raise HTTPException(413, f"Recording too large (limit {MAX_MB} MB)")
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as t:
        t.write(data)
    try:
        return {"text": parsers._media(t.name).strip()}
    except Exception as e:
        raise HTTPException(422, f"Could not read the recording: {e}")
    finally:
        os.unlink(t.name)
