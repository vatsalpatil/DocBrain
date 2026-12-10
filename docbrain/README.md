# DocBrain – upload files, chat with your data

Upload PDF, DOCX, PPTX, XLSX/CSV/TSV, JSON, TXT/MD, MP3/WAV/M4A, MP4/MOV, JPG/PNG (max **50 MB**).
Everything is converted to text, stored in SQLite (FTS5 full-text search), and you can:

- **Dashboard** – file stats, keywords, table statistics (min/max/mean/sum per numeric column), optional AI summary
- **Chat** – ask questions; answers are grounded in your files with sources shown
- **MCP server** – the same search/ask/insights as tools for Claude Desktop or any MCP client
- **REST API** – `/api/upload`, `/api/documents`, `/api/search`, `/api/ask`, `/api/documents/{id}/insights`

**Stack:** FastAPI · SQLite FTS5 · faster-whisper (audio/video, free/local) · React + Vite + TypeScript + Tailwind v4 + shadcn-style components.

## Workspace
Nested folders in the sidebar: create folders and subfolders, drag files (or other folders) between them, drop files onto a
folder to upload there, double-click to rename. Click a folder to scope chat and search to it (and its subfolders).

## Smart model routing
With **Auto** on (Settings), each question is routed to a suitable OpenRouter model: image questions go to a vision model
(the original image is sent), long inputs to a model with a big enough context window, analysis/charts/diagrams to a stronger model,
quick lookups to a faster one. Free models are preferred (toggle). If a model is rate-limited or unavailable the next best is
tried, and several API keys rotate automatically on limits. Live token stats per key are shown in Settings and the header.

## Rich answers
Chat renders markdown, tables, KPI cards, charts, Mermaid flow diagrams and downloadable files; any answer can be
exported as DOCX, PPTX, PDF, XLSX, CSV, MD or TXT.

## AI
Set `OPENROUTER_API_KEY` (and optionally `OPENROUTER_MODEL`, default `openrouter/free`) for real answers via
[OpenRouter](https://openrouter.ai). Without a key, chat returns the best matching passages, so the app works free/offline.

## Run
```
cd backend && pip install -r requirements.txt && uvicorn app.main:app --port 8000
cd frontend && npm install && npm run dev        # http://localhost:5173
```
MCP (Claude Desktop config): `{"command": "python", "args": ["<path>/backend/mcp_server.py"]}`

**Remote MCP (hosted server):** the web app also serves the same tools at `https://<your-host>/mcp` (streamable HTTP). When `DOCBRAIN_PASSWORD` is set, send it as `Authorization: Bearer <password>`.
Claude Code: `claude mcp add --transport http docbrain https://<your-host>/mcp --header "Authorization: Bearer <password>"`
Claude Desktop (via the `mcp-remote` bridge): `{"command": "npx", "args": ["-y", "mcp-remote", "https://<your-host>/mcp", "--header", "Authorization: Bearer <password>"]}`
Tools: `list_folders`, `list_documents`, `search_documents`, `read_document`, `ask_documents`, `document_insights`, `ingest_file`.

## Notes
- Images: filename/size metadata, plus OCR if the Tesseract binary is installed. Legacy `.doc`/`.ppt` must be converted to `.docx`/`.pptx`.
- Tests: `cd backend && pytest` (all formats, size limit, search, ask, insights, real Whisper).

## Architecture and flow

See [ARCHITECTURE.md](ARCHITECTURE.md) for the diagrams and the 10 steps (also shown in the app on the **How it works** tab).
