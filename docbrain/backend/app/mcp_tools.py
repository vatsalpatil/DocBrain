"""DocBrain as an MCP server: search, read and ask your documents from Claude Desktop, Claude Code or any MCP client.

Two ways to use it, same tools:
  * remote: the web server exposes it at  https://<your-host>/mcp  (streamable HTTP, same password as the site)
  * local:  python mcp_server.py  (stdio)
"""
import functools
import os

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from . import ai, insights, settings, store, voice, web

# Host checking is off because the site password (checked for every request, /mcp included) is the protection.
mcp = FastMCP("docbrain", stateless_http=True, json_response=True, streamable_http_path="/",
              transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
              instructions="Search and ask the user's uploaded documents (PDF, Word, Excel, CSV, slides, text, audio, video, images). "
                           "Prefer search_documents or ask_documents; use read_document for a whole file.")


def _tracked(fn):
    """Record each tool call in the activity log (when tracking is on); the call itself is unchanged."""
    @functools.wraps(fn)
    def run(*a, **k):
        if settings.tracking_on():
            try: store.ev_add("mcp", f"{fn.__name__} " + ", ".join(f"{x}={str(v)[:40]}" for x, v in k.items()))
            except Exception: pass
        return fn(*a, **k)
    return run


def _scope(folder: str | None) -> list[int] | None:
    """Optional folder name (any nesting level) limiting a search."""
    if not folder:
        return None
    ids = [f["id"] for f in store.list_folders() if f["name"].lower() == folder.lower()]
    if not ids:
        raise ValueError(f"No folder named '{folder}'. Use list_folders.")
    out: set[int] = set()
    for i in ids:
        out.update(store.doc_ids_in(i))
    return sorted(out)


@mcp.tool()
@_tracked
def list_folders() -> list[dict]:
    """Every folder (id, name, parent_id)."""
    return store.list_folders()


@mcp.tool()
@_tracked
def list_documents(folder: str | None = None) -> list[dict]:
    """List ingested documents (id, name, kind, size), optionally only those inside a folder (by name, including its subfolders)."""
    scope = _scope(folder)
    return [d for d in store.list_docs() if scope is None or d["id"] in scope]


@mcp.tool()
@_tracked
def search_documents(query: str, limit: int = 5, folder: str | None = None) -> list[dict]:
    """Full-text search (typo-tolerant, matches file names too). Returns file name and the matching snippet."""
    return [{k: v for k, v in h.items() if k != "text"} for h in store.search(query, min(max(limit, 1), 20), _scope(folder))]


@mcp.tool()
@_tracked
def read_document(doc_id: int, max_chars: int = 20000) -> dict:
    """The extracted text of one document (cut at max_chars)."""
    d = store.get_doc(doc_id)
    if not d:
        raise ValueError("No such document. Use list_documents.")
    text = d.get("text") or ""
    return {"id": d["id"], "name": d["name"], "chars": len(text), "text": text[:max_chars], "truncated": len(text) > max_chars}


@mcp.tool()
@_tracked
def ask_documents(question: str, folder: str | None = None) -> dict:
    """Answer a question from the stored documents with the app's AI (needs an OpenRouter key in Settings; otherwise returns the best matches)."""
    scope = _scope(folder)
    hits = store.search(question, 5, scope) or (store.sample(scope, 4) if scope else [])
    return ai.answer(question, hits)


@mcp.tool()
@_tracked
def document_insights(doc_id: int) -> dict:
    """Keywords, table statistics (rows, numeric column min/max/mean/sum) and a preview for a document."""
    d = store.get_doc(doc_id)
    if not d:
        raise ValueError("No such document. Use list_documents.")
    return insights.build(d)


@mcp.tool()
@_tracked
def ingest_file(path: str) -> dict:
    """Read a file that exists on the SERVER's disk (pdf, docx, pptx, xlsx, csv, json, audio, video, image) and store it."""
    from . import main
    return main.ingest(path, os.path.basename(path))


@mcp.tool()
@_tracked
def web_search(query: str, limit: int = 5) -> list[dict]:
    """Search the public web (free, no key): title, url, snippet and, for the top results, the start of the page text."""
    return web.search(query, min(max(limit, 1), 8))


@mcp.tool()
@_tracked
def search_memory(query: str, limit: int = 3) -> list[dict]:
    """What DocBrain learned from earlier answers (compact notes with their sources and date)."""
    return [{"question": m["topic"], "note": m["fact"], "origin": m["origin"], "created": m["created"]} for m in store.mem_search(query, min(max(limit, 1), 10))]


@mcp.tool()
@_tracked
def voice_report(doc_id: int, analyse_if_missing: bool = False) -> dict:
    """Tone-of-voice and language report for an audio or video recording in the library: language, transcript in its own script, English translation,
    emotion and sentiment per segment, summary and action items. With analyse_if_missing=True it analyses the recording now (can take a minute or more)."""
    d = store.get_doc(doc_id)
    if not d:
        raise ValueError("No such document. Use list_documents.")
    rep = store.voice_get(doc_id)
    if rep is None and analyse_if_missing:
        path = store.original_path(doc_id, d["kind"])
        rep = voice.build_report(path, d["name"])
        store.voice_save(doc_id, rep)
    if rep is None:
        raise ValueError("No voice report yet. Call again with analyse_if_missing=true, or analyse it in the Voice Lab.")
    return {k: v for k, v in rep.items() if k != "markdown"}
