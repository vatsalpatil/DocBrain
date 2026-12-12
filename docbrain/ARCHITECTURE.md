# DocBrain architecture and flow

These diagrams are also shown in the app, on the **How it works** tab.

## Architecture - what talks to what

```mermaid
flowchart LR
  subgraph Browser["Browser - React, Vite, Tailwind"]
    UI["Chat, Data sources, Viewer, Settings"]
  end
  subgraph API["FastAPI backend"]
    UP["Upload and parse"]
    SR["Search - SQLite FTS5"]
    RT["Model router"]
    KP["Key pool and failover"]
    EX["Export - docx, pptx, pdf, xlsx"]
  end
  subgraph Store["Local storage"]
    DB[("SQLite database")]
    FS[("Original files")]
    ST[("Settings and usage")]
  end
  W["Whisper worker - audio and video"]
  OR["OpenRouter - AI models"]
  MCP["MCP server - for AI assistants"]
  UI -->|"REST and streaming"| API
  UP --> W
  UP --> DB
  UP --> FS
  SR --> DB
  RT --> KP
  KP --> OR
  KP --> ST
  MCP --> DB
```

## Step flow 1 - from file to searchable knowledge

```mermaid
flowchart TD
  A["Drop, pick or paste a file"] --> B{"Under 50 MB and a supported type?"}
  B -- "No" --> X["Clear error message, nothing stored"]
  B -- "Yes" --> C["Detect the format"]
  C --> D["Extract text: PDF, Word, slides, sheets, JSON, images with OCR, audio and video with Whisper"]
  D --> E["Split into chunks and index with FTS5"]
  E --> F["Keep the original for the viewer"]
  F --> G["Shows in Data sources and in every answer"]
```

## Step flow 2 - from question to streamed answer

```mermaid
sequenceDiagram
  participant U as You
  participant UI as Chat UI
  participant API as FastAPI
  participant S as Search index
  participant R as Router
  participant O as OpenRouter
  U->>UI: Ask a question, optionally scoped to a folder
  UI->>API: POST /api/ask/stream
  API->>S: Find the best matching chunks
  S-->>API: Sources
  API->>R: Classify the question and rank models
  R-->>API: Best model first, fallbacks after
  API->>O: Prompt with the sources, using key 1
  alt rate limit or model error
    API->>O: Retry with the next key or next model
  end
  O-->>API: Tokens stream in
  API-->>UI: Server-sent events
  UI-->>U: Markdown, tables, charts, diagrams, files
```

## The steps

| # | Step | What happens | Where |
|---|---|---|---|
| 1 | **Add your data** | Drag and drop, choose files, paste, or record your voice. Files go into any folder you pick. Limit: 50 MB per file. | Data sources tab, chat clip |
| 2 | **Read every format** | Each file type has its own reader: PDF, Word, PowerPoint, Excel and CSV, JSON, text, images (OCR), and audio or video (Whisper speech-to-text in a separate process). | backend/app/parsers.py |
| 3 | **Index it** | Text is split into chunks and stored in SQLite with full-text search (FTS5), so lookups take milliseconds and nothing leaves your computer. | backend/app/store.py |
| 4 | **Organise** | Nested folders with drag and drop, rename and delete. A folder can scope the chat so answers only use that project. | Data sources, /api/folders |
| 5 | **See the original** | The viewer plays video and audio, shows PDFs and images, renders CSV and Excel as tables, slides as cards, and formats JSON and text. | Viewer, /api/documents/{id}/file |
| 6 | **Ask questions** | Your question finds the best matching chunks (the sources). Only those are sent to the AI, which keeps answers grounded and cheap. | /api/ask/stream |
| 7 | **Pick the right model** | The router checks if the question needs vision, a long context or deeper analysis, then ranks free and paid models. If a model or key is rate-limited it fails over to the next one. | backend/app/router.py, ai.py |
| 8 | **Get rich answers** | Answers stream live as Markdown with tables, KPI cards, charts, flow diagrams and downloadable files (docx, pptx, pdf, xlsx, md, txt). | Chat, Rich.tsx, /api/export |
| 9 | **Track usage** | The donut shows tokens or credit used versus remaining, per key, in real time. Set a budget to get a percentage even on uncapped keys. | Settings > Usage |
| 10 | **Use it from other tools** | An MCP server exposes search, list, ask, insights and ingest so AI assistants can use your documents directly. | backend/mcp_server.py |

## Added later

- **Thinking steps**: `/api/ask/stream` also emits `step` events (understand, search, read, write); the chat shows them one by one, then types the answer at a fixed pace.
- **Retrieval**: stopword and typo handling, short follow-ups joined to the previous question, file-name matching, rare-word reranking, and chosen files used even without a word match (`store.py`).
- **Web search** (`web.py`): free DuckDuckGo search with a Wikipedia fallback, top pages read safely (public addresses only), results added as extra excerpts when asked or when the globe is on.
- **Memory** (`store.py`, `mem_*`): short dated notes learned from grounded answers; used for related questions in new chats, never when the chat is limited to chosen files; managed in Settings.
- **Activity tracking**: a local event log (questions, uploads, web searches, MCP calls) with a summary of what is stored; switchable and clearable in Settings.
- **Sign-in** (`auth.py`): optional password (`DOCBRAIN_PASSWORD`) with a login page and cookie, bearer or basic for scripts, and OAuth 2.1 with PKCE and dynamic client registration for MCP apps.
- **MCP** (`mcp_tools.py`): nine tools served over `/mcp` (streamable HTTP) and stdio (`mcp_server.py`).
- **Hosting**: `nixpacks.toml` and `Dockerfile` build one image where FastAPI serves the website, the API and `/mcp`; all data lives on a `/data` volume.
- **Voice Lab** (`voice.py`, `live_stt.py`, `whisper_worker.py`): two Whisper worker processes (live dictation and batch analysis); recordings are transcribed with timestamps in their own language (Gujarati text is converted from Devanagari to Gujarati script), translated to English by the AI model or Whisper, and analysed for pitch, loudness, pace and pauses per segment against the speaker's own average. That tone is combined with the sentiment of the words into an emotion per segment, with a tone-versus-words check, summary and action items. Jobs run in the background (`/api/voice/jobs`), reports are saved with the recording (`voice_reports`), and the searchable text of a saved recording holds the transcript, translation and tone.
- **Questions in Hindi or Gujarati**: translated to English for the search (a step in the thinking panel) and answered in the question's language; a Listen button reads answers aloud with the browser's own voices.
- **Accuracy pipeline** (`stt_models.py`, `langid.py`, `whisper_worker.py`): language-specific speech models, language detection that checks what the Gujarati and Hindi models write against common-word lists, offline NLLB translation, low-confidence segments flagged, and a re-analyse prompt when the language is uncertain. Measured on FLEURS speech: see `docbrain/video/work` notes in the repository history.
