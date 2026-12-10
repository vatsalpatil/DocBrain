"""MCP server: lets Claude Desktop / any MCP client search and ingest your documents.
Run: python mcp_server.py   (stdio transport)"""
import os

from mcp.server.fastmcp import FastMCP

from app import ai, insights, main, store

mcp = FastMCP("docbrain")


@mcp.tool()
def search_documents(query: str, limit: int = 5) -> list[dict]:
    """Full-text search across all ingested documents; returns file name and matching snippet."""
    return [{k: v for k, v in h.items() if k != "text"} for h in store.search(query, limit)]


@mcp.tool()
def list_documents() -> list[dict]:
    """List every ingested document."""
    return store.list_docs()


@mcp.tool()
def ask_documents(question: str) -> dict:
    """Answer a question from the stored documents (uses OpenRouter if OPENROUTER_API_KEY is set)."""
    return ai.answer(question, store.search(question, 5))


@mcp.tool()
def document_insights(doc_id: int) -> dict:
    """Keywords, table statistics (rows, numeric column min/max/mean/sum) and preview for a document."""
    return insights.build(store.get_doc(doc_id))


@mcp.tool()
def ingest_file(path: str) -> dict:
    """Read a local file (pdf, docx, pptx, xlsx, csv, json, audio, video, image) and store it."""
    return main.ingest(path, os.path.basename(path))


if __name__ == "__main__":
    mcp.run()
