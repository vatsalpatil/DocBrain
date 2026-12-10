// Generated from the same source as ARCHITECTURE.md. Edit docbrain/samples/make_flow.py if you change it.
export const DIAGRAMS = [
 {
  "id": "arch",
  "title": "Architecture - what talks to what",
  "code": "flowchart LR\n  subgraph Browser[\"Browser - React, Vite, Tailwind\"]\n    UI[\"Chat, Data sources, Viewer, Settings\"]\n  end\n  subgraph API[\"FastAPI backend\"]\n    UP[\"Upload and parse\"]\n    SR[\"Search - SQLite FTS5\"]\n    RT[\"Model router\"]\n    KP[\"Key pool and failover\"]\n    EX[\"Export - docx, pptx, pdf, xlsx\"]\n  end\n  subgraph Store[\"Local storage\"]\n    DB[(\"SQLite database\")]\n    FS[(\"Original files\")]\n    ST[(\"Settings and usage\")]\n  end\n  W[\"Whisper worker - audio and video\"]\n  OR[\"OpenRouter - AI models\"]\n  MCP[\"MCP server - for AI assistants\"]\n  UI -->|\"REST and streaming\"| API\n  UP --> W\n  UP --> DB\n  UP --> FS\n  SR --> DB\n  RT --> KP\n  KP --> OR\n  KP --> ST\n  MCP --> DB"
 },
 {
  "id": "ingest",
  "title": "Step flow 1 - from file to searchable knowledge",
  "code": "flowchart TD\n  A[\"Drop, pick or paste a file\"] --> B{\"Under 50 MB and a supported type?\"}\n  B -- \"No\" --> X[\"Clear error message, nothing stored\"]\n  B -- \"Yes\" --> C[\"Detect the format\"]\n  C --> D[\"Extract text: PDF, Word, slides, sheets, JSON, images with OCR, audio and video with Whisper\"]\n  D --> E[\"Split into chunks and index with FTS5\"]\n  E --> F[\"Keep the original for the viewer\"]\n  F --> G[\"Shows in Data sources and in every answer\"]"
 },
 {
  "id": "ask",
  "title": "Step flow 2 - from question to streamed answer",
  "code": "sequenceDiagram\n  participant U as You\n  participant UI as Chat UI\n  participant API as FastAPI\n  participant S as Search index\n  participant R as Router\n  participant O as OpenRouter\n  U->>UI: Ask a question, optionally scoped to a folder\n  UI->>API: POST /api/ask/stream\n  API->>S: Find the best matching chunks\n  S-->>API: Sources\n  API->>R: Classify the question and rank models\n  R-->>API: Best model first, fallbacks after\n  API->>O: Prompt with the sources, using key 1\n  alt rate limit or model error\n    API->>O: Retry with the next key or next model\n  end\n  O-->>API: Tokens stream in\n  API-->>UI: Server-sent events\n  UI-->>U: Markdown, tables, charts, diagrams, files"
 }
]
export const STEPS = [
 {
  "n": "1",
  "title": "Add your data",
  "text": "Drag and drop, choose files, paste, or record your voice. Files go into any folder you pick. Limit: 50 MB per file.",
  "where": "Data sources tab, chat clip"
 },
 {
  "n": "2",
  "title": "Read every format",
  "text": "Each file type has its own reader: PDF, Word, PowerPoint, Excel and CSV, JSON, text, images (OCR), and audio or video (Whisper speech-to-text in a separate process).",
  "where": "backend/app/parsers.py"
 },
 {
  "n": "3",
  "title": "Index it",
  "text": "Text is split into chunks and stored in SQLite with full-text search (FTS5), so lookups take milliseconds and nothing leaves your computer.",
  "where": "backend/app/store.py"
 },
 {
  "n": "4",
  "title": "Organise",
  "text": "Nested folders with drag and drop, rename and delete. A folder can scope the chat so answers only use that project.",
  "where": "Data sources, /api/folders"
 },
 {
  "n": "5",
  "title": "See the original",
  "text": "The viewer plays video and audio, shows PDFs and images, renders CSV and Excel as tables, slides as cards, and formats JSON and text.",
  "where": "Viewer, /api/documents/{id}/file"
 },
 {
  "n": "6",
  "title": "Ask questions",
  "text": "Your question finds the best matching chunks (the sources). Only those are sent to the AI, which keeps answers grounded and cheap.",
  "where": "/api/ask/stream"
 },
 {
  "n": "7",
  "title": "Pick the right model",
  "text": "The router checks if the question needs vision, a long context or deeper analysis, then ranks free and paid models. If a model or key is rate-limited it fails over to the next one.",
  "where": "backend/app/router.py, ai.py"
 },
 {
  "n": "8",
  "title": "Get rich answers",
  "text": "Answers stream live as Markdown with tables, KPI cards, charts, flow diagrams and downloadable files (docx, pptx, pdf, xlsx, md, txt).",
  "where": "Chat, Rich.tsx, /api/export"
 },
 {
  "n": "9",
  "title": "Track usage",
  "text": "The donut shows tokens or credit used versus remaining, per key, in real time. Set a budget to get a percentage even on uncapped keys.",
  "where": "Settings > Usage"
 },
 {
  "n": "10",
  "title": "Use it from other tools",
  "text": "An MCP server exposes search, list, ask, insights and ingest so AI assistants can use your documents directly.",
  "where": "backend/mcp_server.py"
 }
]
