# DocBrain – upload files, chat with your data

Upload PDF, DOCX, PPTX, XLSX/CSV/TSV, JSON, TXT/MD, MP3/WAV/M4A, MP4/MOV, JPG/PNG (max **50 MB**). Everything is converted to text and stored in
SQLite (FTS5 full-text search). Then you can chat with it, see the steps it takes, search the web too, connect it to Claude through MCP, and host it for others.

## Quick start (your own computer)

You need **Python 3.10+** and **Node.js 20+**. Nothing else.

```
git clone https://github.com/vatsalpatil/DocBrain.git
cd DocBrain/docbrain
python run.py
```

`run.py` creates a private environment, installs everything (first run takes a few minutes), starts the **backend on http://localhost:8000** and the
**website on http://localhost:5173**, and opens your browser. Press **Ctrl+C** to stop. On Windows you can also use `py run.py`.

1. Open **Data sources** and add some files (or drop them into the chat).
2. Ask questions in **Chat**. For written AI answers add a free key from [openrouter.ai/keys](https://openrouter.ai/keys) in **Settings > API keys**.
   Without a key you still get the best matching passages, so it works offline.
3. Optional: use it from Claude, see below.

Full step-by-step guide with troubleshooting: **[GETTING_STARTED.md](GETTING_STARTED.md)**.

Other ways to start it:

| Way | Command | Notes |
|---|---|---|
| One port, built site | `python run.py --prod` | Builds the website and serves everything on http://localhost:8000 |
| Editor Run button | open `backend/app/main.py`, press Run (play) | Starts the API (and the built website if `frontend/dist` exists). `.vscode/launch.json` also has "everything (run.py)" |
| Two terminals | `cd backend && pip install -r requirements.txt && uvicorn app.main:app --port 8000` and `cd frontend && npm install && npm run dev` | The classic way |
| Docker | `docker compose up --build` | Then http://localhost:8000. Set `DOCBRAIN_PASSWORD` in `docker-compose.yml` on a shared machine |

Ports busy? `python run.py --port 8100 --web-port 5300`. Run `python run.py --help` for all options.

## Connect Claude (MCP)

DocBrain is an MCP server, so Claude Code, Claude Desktop or any MCP app can search and ask your documents. After it is running:

```
python run.py --mcp-config        # prints ready-to-paste commands with the right paths for your computer
```

- **Claude Code over HTTP (server running):** `claude mcp add --transport http docbrain http://localhost:8000/mcp`
- **Claude Code on your computer (no server needed):** `claude mcp add docbrain -- <path to .venv python> <path to backend/mcp_server.py>` (the command above prints it)
- **Claude Desktop:** paste the JSON from `--mcp-config` into `claude_desktop_config.json` and restart it.

Tools: `list_folders`, `list_documents`, `search_documents`, `read_document`, `ask_documents`, `document_insights`, `search_memory`, `web_search`, `ingest_file`.
Only `ask_documents` needs an OpenRouter key. Hosted at a public address? Set `DOCBRAIN_PASSWORD` and MCP apps get a browser sign-in page (see below).

## What it does

- **Chat** – answers grounded in your files with source badges, tables, KPI cards, charts and diagrams; you watch the steps it takes; it can search the web (globe button) and remembers what it learned.
- **Data sources** – nested folders, a viewer for every format, drag and drop.
- **Settings** – several OpenRouter keys with failover, model routing, 20 themes and 10 fonts, memory, MCP, and activity tracking.
- **How it works** – animated architecture map with guided tours.
- **REST API** – `/api/upload`, `/api/documents`, `/api/search`, `/api/ask/stream` (interactive docs at `/docs`).

**Stack:** FastAPI · SQLite FTS5 · faster-whisper (audio/video, free and local) · React + Vite + TypeScript + Tailwind v4.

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

## Hosting it for other people
Build with the `Dockerfile` (or `nixpacks.toml`, which is what Dokploy uses), mount a volume at `/data`, and set `DOCBRAIN_PASSWORD` (the sign-in also asks for a user ID: `admin`, or whatever `DOCBRAIN_USER` is set to, and `DOCBRAIN_DEMO=1` for a public demo where nobody can see or change the API keys, change settings or delete data). The web app, the API and
`https://<your-host>/mcp` then run on one port behind a sign-in page; MCP apps that support OAuth open that page in the browser and finish connecting after you
enter the password. Scripts can send `Authorization: Bearer <password>` instead.

## Notes
- Images: filename/size metadata, plus OCR if the Tesseract binary is installed. Legacy `.doc`/`.ppt` must be converted to `.docx`/`.pptx`.
- Tests: `cd backend && pytest` (all formats, size limit, search, ask, insights, real Whisper).

## Architecture and flow

See [ARCHITECTURE.md](ARCHITECTURE.md) for the diagrams and the 10 steps (also shown in the app on the **How it works** tab).
