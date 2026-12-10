# DocBrain – upload files, chat with your data

Upload PDF, DOCX, PPTX, XLSX/CSV/TSV, JSON, TXT/MD, MP3/WAV/M4A, MP4/MOV, JPG/PNG (max **50 MB**).
Everything is converted to text, stored in SQLite (FTS5 full-text search), and you can:

- **Dashboard** – file stats, keywords, table statistics (min/max/mean/sum per numeric column), optional AI summary
- **Chat** – ask questions; answers are grounded in your files with sources shown
- **MCP server** – the same search/ask/insights as tools for Claude Desktop or any MCP client
- **REST API** – `/api/upload`, `/api/documents`, `/api/search`, `/api/ask`, `/api/documents/{id}/insights`

**Stack:** FastAPI · SQLite FTS5 · faster-whisper (audio/video, free/local) · React + Vite + TypeScript + Tailwind v4 + shadcn-style components.

## AI
Set `OPENROUTER_API_KEY` (and optionally `OPENROUTER_MODEL`, default a free Llama model) for real answers via
[OpenRouter](https://openrouter.ai). Without a key, chat returns the best matching passages, so the app works free/offline.

## Run
```
cd backend && pip install -r requirements.txt && uvicorn app.main:app --port 8000
cd frontend && npm install && npm run dev        # http://localhost:5173
```
MCP (Claude Desktop config): `{"command": "python", "args": ["<path>/backend/mcp_server.py"]}`

## Notes
- Images: filename/size metadata, plus OCR if the Tesseract binary is installed. Legacy `.doc`/`.ppt` must be converted to `.docx`/`.pptx`.
- Tests: `cd backend && pytest` (all formats, size limit, search, ask, insights, real Whisper).
