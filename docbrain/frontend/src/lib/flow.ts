// Text for the How it works tab. Keep it in step with docbrain/ARCHITECTURE.md.
export const DIAGRAMS = [
 {
  "id": "arch",
  "title": "Architecture - what talks to what",
  "code": "flowchart LR\n  subgraph Browser[\"Browser - React, Vite, Tailwind\"]\n    UI[\"Chat, Data sources, Viewer, Settings\"]\n  end\n  subgraph API[\"FastAPI backend\"]\n    UP[\"Upload and parse\"]\n    AU[\"Sign-in and OAuth\"]\n    WB[\"Web search\"]\n    MM[\"Memory notes\"]\n    SR[\"Search - SQLite FTS5\"]\n    RT[\"Model router\"]\n    KP[\"Key pool and failover\"]\n    EX[\"Export - docx, pptx, pdf, xlsx\"]\n  end\n  subgraph Store[\"Local storage\"]\n    DB[(\"SQLite database\")]\n    FS[(\"Original files\")]\n    ST[(\"Settings and usage\")]\n  end\n  W[\"Whisper worker - audio and video\"]\n  OR[\"OpenRouter - AI models\"]\n  MCP[\"MCP endpoint /mcp and stdio - for AI assistants\"]\n  UI -->|\"REST and streaming\"| API\n  UI -->|\"/login\"| AU\n  SR --> MM\n  WB --> NET[\"The web, only when asked\"]\n  UP --> W\n  UP --> DB\n  UP --> FS\n  SR --> DB\n  RT --> KP\n  KP --> OR\n  KP --> ST\n  MCP --> DB"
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
  { n: '1', title: 'Add your data', text: 'Drag and drop, choose files, paste, or record your voice. Files go into any folder you pick. Limit: 50 MB per file.', where: 'Data sources tab, chat clip' },
  { n: '2', title: 'Read every format', text: 'Each file type has its own reader: PDF, Word, PowerPoint, Excel and CSV, JSON, text, images (OCR), and audio or video (Whisper speech-to-text in a separate process).', where: 'backend/app/parsers.py' },
  { n: '3', title: 'Index it', text: 'Text is split into chunks and stored in SQLite with full-text search (FTS5). Lookups take milliseconds; large files of several MB are indexed in seconds.', where: 'backend/app/store.py' },
  { n: '4', title: 'Organise', text: 'Nested folders with drag and drop, rename, copy and delete. Tell the chat "move these to folder X" and it does it without calling the AI. A nested picker limits answers to chosen folders and files.', where: 'Data sources, Work on picker' },
  { n: '5', title: 'See the original', text: 'The viewer plays video and audio, shows PDFs and images, renders CSV and Excel as tables, slides as cards, and formats JSON and text.', where: 'Viewer, /api/documents/{id}/file' },
  { n: '6', title: 'Ask and watch it think', text: 'Greetings and questions about DocBrain itself are answered directly. Any other question is cleaned up (typos, filler words, follow-ups) and matched to the best excerpts, including file names. You see each step, then the answer streams in with source badges. The AI is called once and makes no tool calls.', where: '/api/ask/stream, Thinking.tsx' },
  { n: '7', title: 'Pick the right model', text: 'The router prefers free, efficient models and checks for vision, long context or deeper analysis. If a model or key is rate-limited or returns nothing it fails over to the next one. Settings are fixed (temperature 0) so answers repeat.', where: 'backend/app/router.py, ai.py' },
  { n: '8', title: 'Get rich answers', text: 'Answers are at least 50 words with the relevant figures, plus tables, KPI cards, charts and flow diagrams for numbers. Ask for a file and a download card offers Excel or CSV, with other formats on request.', where: 'Chat, Rich.tsx, /api/export' },
  { n: '9', title: 'Search the web too', text: 'Say "search the web" or switch on the globe. Free web results are added next to your files and linked under the answer. Only the search words leave your server.', where: 'backend/app/web.py' },
  { n: '10', title: 'Remember what it learned', text: 'After a grounded answer DocBrain keeps a short dated note. Related questions in new chats start from these notes. Read, delete or switch them off in Settings > Memory.', where: 'Settings > Memory, store.py' },
  { n: '11', title: 'Sign in and connect other apps', text: 'On a server a sign-in page protects everything. MCP apps connect to /mcp, a browser sign-in opens once, and the connection completes. Ten tools are offered (list_folders, list_documents, search_documents, read_document, ask_documents, document_insights, search_memory, web_search, ingest_file, voice_report).', where: 'auth.py, mcp_tools.py, Settings > MCP' },
  { n: '12', title: 'Understand voices in English, Hindi, Gujarati and Marathi', text: 'The Voice Lab turns a recording into a transcript in its own script, an English translation, and the tone of voice: emotion and sentiment over time, with a summary and action items. You choose Low, Medium or High accuracy, which decides the speech model. Dictation in the chat speaks the same four languages and shows "Heard as ... Not right?" so you can read it again in another language.', where: 'Voice Lab, backend/app/voice.py' },
  { n: '13', title: 'Ask in your own language', text: 'A question in Hindi or Gujarati is translated for the search, answered in your language over English documents, and any answer can be read aloud with the Listen button.', where: 'Chat, /api/ask/stream' },
  { n: '14', title: 'Track usage and data', text: 'The donut shows tokens used versus remaining. Settings > Data & activity shows documents, storage, questions, web searches and MCP calls, with a log you can switch off or clear.', where: 'Settings > Usage, Data & activity' },
]
