import { AudioLines, Bot, Brain, Database, FileDown, FolderTree, Globe, History, KeyRound, LayoutDashboard, LogIn, MessageSquare, Mic, Route, Search, Settings, ShieldCheck, Sparkles, Upload, Server, FileText, HardDrive, Gauge, type LucideIcon } from 'lucide-react'
import { Pause, Play } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { cn } from '@/lib/utils'

type Lane = 'ui' | 'api' | 'engine' | 'data' | 'ai'
type N = { id: string; lane: Lane; row: number; title: string; sub: string; icon: LucideIcon; desc: string; where: string }

const LANES: Record<Lane, { x: number; w: number; label: string; color: string }> = {
  ui: { x: 14, w: 216, label: 'EXPERIENCE', color: '#8b5cf6' },
  api: { x: 262, w: 216, label: 'API', color: '#22d3ee' },
  engine: { x: 510, w: 236, label: 'ENGINES', color: '#34d399' },
  data: { x: 778, w: 208, label: 'DATA AND AI', color: '#fbbf24' },
  ai: { x: 778, w: 208, label: '', color: '#f472b6' },
}
const NW: Record<Lane, number> = { ui: 188, api: 188, engine: 208, data: 180, ai: 180 }
const ROW0 = 84, ROWH = 70, NH = 52

const NODES: N[] = [
  { id: 'ui_data', lane: 'ui', row: 0, title: 'Data sources', sub: 'Import and view files', icon: FolderTree, desc: 'Drop or choose files, organise them in nested folders, and open any file in the viewer (tables, slides, players).', where: 'DataSources.tsx, DataTree.tsx, Viewer.tsx' },
  { id: 'ui_chat', lane: 'ui', row: 1, title: 'Chat', sub: 'Type or speak, streaming, web', icon: MessageSquare, desc: 'Ask about all documents or any mix of folders and files (nested picker), by typing or with the microphone (English, Hindi, Gujarati, Marathi). You watch the steps it takes, then the answer types out with source badges, tables, KPI cards, charts and downloads. Greetings and questions about DocBrain itself are answered directly, without searching your files. After dictation you can re-read the same recording as another language with one click.', where: 'Chat.tsx, Thinking.tsx, Rich.tsx, useDictation.ts' },
  { id: 'ui_view', lane: 'ui', row: 2, title: 'Viewer', sub: 'Original-format preview', icon: LayoutDashboard, desc: 'Plays video and audio, shows PDFs and images, renders CSV and Excel as tables, slides as cards, and formats JSON and text.', where: 'Viewer.tsx, preview.py' },
  { id: 'ui_set', lane: 'ui', row: 3, title: 'Settings', sub: 'Keys, memory, MCP, activity', icon: Settings, desc: 'Add several OpenRouter keys (show or hide them), choose auto or fixed model, 20 themes and 10 fonts, read or clear what DocBrain has learned, copy the MCP connection commands, and see what is stored and how it is used.', where: 'SettingsPage.tsx, MemorySection, McpSection, ActivitySection' },
  { id: 'ui_hist', lane: 'ui', row: 4, title: 'Chat history', sub: 'Saved on the server, shared', icon: History, desc: 'Every conversation is saved on the server, so everyone who signs in sees the same history: search, rename, delete.', where: 'ChatHistory.tsx, lib/chats.ts, /api/chats' },
  { id: 'ui_mcp', lane: 'ui', row: 5, title: 'AI assistants', sub: 'Claude and others via MCP', icon: Bot, desc: 'Claude Code, Claude Desktop or any MCP app connects to https://your-site/mcp. A browser sign-in page opens once; after you enter the password the connection completes by itself.', where: 'backend/app/mcp_tools.py' },
  { id: 'ui_voice', lane: 'ui', row: 7, title: 'Voice Lab', sub: 'English, Hindi, Gujarati, Marathi', icon: AudioLines, desc: 'Record (choose the microphone) or upload a voice, pick the language and Low, Medium or High accuracy. You get the words in their own script, an English translation, and how it was said: tone, emotion and sentiment over time, with a summary and action items.', where: 'VoiceLab.tsx, VoiceReport.tsx' },
  { id: 'ui_login', lane: 'ui', row: 6, title: 'Sign-in page', sub: 'Password, cookie', icon: LogIn, desc: 'On a public server the site shows a sign-in page. One password (DOCBRAIN_PASSWORD) opens it, and a 30-day cookie keeps you signed in. Locally there is no password.', where: 'auth.py' },

  { id: 'api_up', lane: 'api', row: 0, title: 'Upload', sub: 'POST /api/upload', icon: Upload, desc: 'Checks the 50 MB limit and file type, then hands the file to the parsers and stores the original.', where: 'main.py' },
  { id: 'api_ask', lane: 'api', row: 1, title: 'Ask (stream)', sub: 'POST /api/ask/stream', icon: Sparkles, desc: 'First decides whether the question is about your files or about DocBrain itself or general (then no search). For file questions: translates a Hindi or Gujarati question offline, finds the best chunks, analysed recordings, memory notes and (if asked) web pages, picks a model, and makes ONE streamed AI call. The AI cannot call tools itself: all searching is done by this code before the call. Streams step, token and done events as server-sent events.', where: 'main.py, ai.py' },
  { id: 'api_doc', lane: 'api', row: 2, title: 'Documents', sub: 'Folders, preview, file', icon: FileText, desc: 'List, move, copy, rename and delete documents and folders. Serves previews and the original file with range requests so media can seek.', where: 'main.py, preview.py' },
  { id: 'api_set', lane: 'api', row: 3, title: 'Settings, memory, activity', sub: 'Keys, notes, logs', icon: Gauge, desc: 'Key pool management, token budget, live usage, memory notes, the MCP switch and the activity log with its tracking switch.', where: 'main.py, settings.py' },
  { id: 'api_exp', lane: 'api', row: 4, title: 'Export', sub: 'POST /api/export', icon: FileDown, desc: 'Builds real downloadable files from an answer: xlsx and csv by default, plus docx, pptx, pdf, html, md and txt on request, with tables, KPI and chart blocks.', where: 'export.py' },
  { id: 'api_mcp', lane: 'api', row: 5, title: 'MCP endpoint', sub: '/mcp (HTTP) and stdio', icon: Server, desc: 'Ten tools other AI apps can call: list_folders, list_documents, search_documents, read_document, ask_documents, document_insights, search_memory, web_search, ingest_file and voice_report. Only ask_documents uses an AI model; the rest are plain lookups or run the local models. Same tools over the web address and the local stdio server.', where: 'mcp_tools.py, mcp_server.py' },
  { id: 'api_tx', lane: 'api', row: 8, title: 'Dictation', sub: 'POST /api/transcribe', icon: Mic, desc: 'The chat microphone. Cleans the audio, finds the language (or uses the one you picked), and returns the text only. No AI model and no storage: it uses the local speech models, so it never hits a daily limit.', where: 'main.py (transcribe)' },
  { id: 'api_voice', lane: 'api', row: 7, title: 'Voice jobs', sub: 'POST /api/voice/jobs', icon: AudioLines, desc: 'Starts a background analysis of a recording and reports progress. The result is saved with the file, so it is searchable and shows again instantly. Chat dictation uses the lighter POST /api/transcribe instead (text only, nothing stored).', where: 'main.py, voice.py' },
  { id: 'api_auth', lane: 'api', row: 6, title: 'Sign-in and OAuth', sub: '/login, /oauth/*', icon: ShieldCheck, desc: 'Checks the cookie, a bearer token or the password on every request. For MCP apps it offers OAuth with PKCE: the app registers itself, sends you to the sign-in page, and receives a token that renews itself.', where: 'auth.py' },

  { id: 'parse', lane: 'engine', row: 0, title: 'Parsers', sub: 'PDF, Office, sheets, OCR', icon: FileText, desc: 'One reader per format: PDF, Word, PowerPoint, Excel, CSV, JSON, text and images (OCR) become searchable text.', where: 'parsers.py' },
  { id: 'whisper', lane: 'engine', row: 1, title: 'Whisper worker', sub: 'Speech to text, 7 models', icon: Mic, desc: 'Speech-to-text (faster-whisper) in a separate long-lived process, so a native crash can never take the API down. It holds the speech models in memory (base, small, large-v3, large-v3-turbo, tuned Gujarati, two tuned Hindi) and keeps several loaded so the next request does not wait. Long Gujarati, Hindi and Marathi speech is cut into pieces of 7 seconds at pauses so sentences are never cut off.', where: 'whisper_worker.py, live_stt.py' },
  { id: 'search', lane: 'engine', row: 2, title: 'Search', sub: 'FTS5, typos, file names', icon: Search, desc: 'Full-text search over chunks with stemming and typo repair. Rare question words and matching file names count more than repeated common words, and chosen files are used even when no word matches.', where: 'store.py' },
  { id: 'router', lane: 'engine', row: 3, title: 'Model router', sub: 'Picks the best AI model', icon: Route, desc: 'Reads the OpenRouter catalogue (refreshed every 10 minutes), classifies the question (vision, long context, complex) and ranks up to 5 free, efficient models; in manual mode it uses the one you chose. Temperature 0 and a fixed seed keep answers repeatable.', where: 'router.py' },
  { id: 'keys', lane: 'engine', row: 4, title: 'Key pool', sub: 'Failover and cooldown', icon: KeyRound, desc: 'Rotates keys on 429, 401, 402 or 403, and skips to the next model on model errors or empty replies, before the first token.', where: 'settings.py, ai.py' },
  { id: 'memory', lane: 'engine', row: 5, title: 'Memory', sub: 'Learns from answers', icon: Brain, desc: 'After a grounded answer it keeps a short note (question, answer, sources, date). New chats on related topics get the note as extra, dated context. Not used when you limit a chat to chosen files. Switch off or delete in Settings.', where: 'store.py (mem_*), main.py' },
  { id: 'voice', lane: 'engine', row: 7, title: 'Voice engine', sub: 'Language, tone, emotion', icon: AudioLines, desc: 'Cleans the recording (hum removed, quiet speech raised), has the models transcribe it (the model made for that language, Gujarati converted to Gujarati script), translates offline with NLLB-200, and measures pitch, loudness, pace and pauses in windows of about 1.5 seconds against the speaker\'s own average. That is combined with the sentiment of the words (word list plus AI scoring) into an emotion per window, and it flags where tone and words disagree.', where: 'voice.py, live_stt.py, whisper_worker.py' },
  { id: 'langid', lane: 'engine', row: 8, title: 'Language check', sub: 'Gujarati vs Hindi vs English', icon: Mic, desc: 'Whisper alone calls short Gujarati "Hindi" with 90 percent certainty. So for Auto the Gujarati, Hindi and English models each write the start of the recording, and the words they write decide (real Gujarati words from the Gujarati model, Hindi words from the Hindi model). Checked on 20 test clips: Gujarati 8 of 8, Hindi 6 of 6.', where: 'langid.py, whisper_worker.py (detect)' },
  { id: 'web', lane: 'engine', row: 6, title: 'Web search', sub: 'Free, no key', icon: Globe, desc: 'When you say "search the web" or turn on the globe, it searches DuckDuckGo (Wikipedia as backup), reads the top pages safely (public addresses only) and adds them as extra excerpts. Links appear under the answer.', where: 'web.py' },

  { id: 'db', lane: 'data', row: 0, title: 'SQLite + FTS5', sub: 'Documents, chunks, notes', icon: Database, desc: 'Documents, chunks, memory notes and the activity log live in one local database. No cloud database.', where: 'docbrain.db' },
  { id: 'files', lane: 'data', row: 1, title: 'Original files', sub: 'For the viewer', icon: HardDrive, desc: 'The uploaded originals, kept so the viewer can show tables, play media and offer downloads.', where: 'backend/uploads/' },
  { id: 'cfg', lane: 'data', row: 3, title: 'Settings and tokens', sub: 'Keys, counters, OAuth', icon: Gauge, desc: 'Your keys, preferences, per-key token counters and connected-app tokens. On a server all of it sits on one persistent volume (/data).', where: 'settings.json, usage.json, oauth.json' },
  { id: 'or', lane: 'ai', row: 4, title: 'OpenRouter', sub: 'AI models', icon: Sparkles, desc: 'The AI service. Only your question and the matching text snippets are sent.', where: 'openrouter.ai' },
  { id: 'net', lane: 'ai', row: 5, title: 'The web', sub: 'Only when asked', icon: Globe, desc: 'Reached only for a web search, with just the search words. Nothing from your files is sent.', where: 'duckduckgo.com, wikipedia.org' },
]
const EDGES: [string, string][] = [
  ['ui_data', 'api_up'], ['ui_chat', 'api_ask'], ['ui_view', 'api_doc'], ['ui_set', 'api_set'], ['ui_mcp', 'api_mcp'], ['ui_chat', 'api_exp'], ['ui_login', 'api_auth'], ['ui_voice', 'api_voice'], ['ui_chat', 'api_tx'], ['api_tx', 'langid'], ['langid', 'whisper'], ['api_voice', 'langid'], ['api_voice', 'whisper'], ['api_voice', 'voice'], ['voice', 'keys'], ['voice', 'db'],
  ['api_up', 'parse'], ['parse', 'whisper'], ['api_ask', 'search'], ['api_ask', 'router'], ['api_ask', 'memory'], ['api_ask', 'web'], ['api_doc', 'search'], ['api_set', 'keys'], ['api_set', 'memory'], ['api_mcp', 'search'], ['api_mcp', 'web'], ['api_auth', 'cfg'],
  ['parse', 'db'], ['parse', 'files'], ['search', 'db'], ['memory', 'db'], ['router', 'keys'], ['keys', 'or'], ['keys', 'cfg'], ['web', 'net'],
]

type Hop = { a: string; b: string; text: string }
type Scenario = { id: string; label: string; color: string; hops: Hop[] }
/** Guided tours: each hop lights the connection between two blocks and says what happens there. */
const SCENARIOS: Scenario[] = [
  { id: 'ask', label: 'Ask a question', color: '#22d3ee', hops: [
    { a: 'ui_chat', b: 'api_ask', text: 'You type or dictate a question. The chat sends it to the API and listens for a stream of events. If it is a greeting or about DocBrain itself ("which languages do you speak?"), the API skips the search and the AI answers directly.' },
    { a: 'api_ask', b: 'search', text: 'A Hindi or Gujarati question is first translated offline. Then it is cleaned up (typos, filler words, follow-ups) and matched against the full-text index, including file names.' },
    { a: 'search', b: 'db', text: 'SQLite returns the best matching chunks in milliseconds. Questions about tone or emotion also pull in the analysed recordings.' },
    { a: 'api_ask', b: 'memory', text: 'Related notes from earlier answers are looked up and added as dated context.' },
    { a: 'api_ask', b: 'router', text: 'The router decides what the question needs (vision, length, depth) and ranks up to 5 models, free and efficient first.' },
    { a: 'router', b: 'keys', text: 'The key pool picks a key. A rate-limited key or a failing model is skipped before the first word.' },
    { a: 'keys', b: 'or', text: 'ONE AI call: your question, the last 4 messages and the matching snippets (at most about 6,000 characters). The AI does not call any tools. The answer streams back and types out in the chat.' },
  ] },
  { id: 'dictate', label: 'Speak to the chat', color: '#38bdf8', hops: [
    { a: 'ui_chat', b: 'api_tx', text: 'You press the microphone and speak, then press the tick. The recording is sent to the server.' },
    { a: 'api_tx', b: 'langid', text: 'The recording is cleaned (hum removed, quiet speech raised). If the language is Auto, the Gujarati, Hindi and English models each write the start and the words decide the language.' },
    { a: 'langid', b: 'whisper', text: 'The model made for that language writes the text: tuned Gujarati, Hindi, Marathi or English. Long speech is cut into short pieces at pauses so the end is never lost.' },
    { a: 'ui_chat', b: 'api_ask', text: 'The words appear in the box. "Heard as Gujarati. Not right?" lets you read the same recording again as another language. When you press send, the normal question flow starts.' },
  ] },
  { id: 'upload', label: 'Add a file', color: '#34d399', hops: [
    { a: 'ui_data', b: 'api_up', text: 'You drop a file. The API checks the 50 MB limit and the file type.' },
    { a: 'api_up', b: 'parse', text: 'The right reader turns the file into text: PDF, Office, sheets, JSON, images with OCR.' },
    { a: 'parse', b: 'whisper', text: 'Audio and video go to the speech worker, a separate process, and come back as text.' },
    { a: 'parse', b: 'db', text: 'The text is split into chunks and added to the search index.' },
    { a: 'parse', b: 'files', text: 'The original is kept so the viewer can show tables, play media and offer downloads.' },
  ] },
  { id: 'web', label: 'Search the web', color: '#f472b6', hops: [
    { a: 'ui_chat', b: 'api_ask', text: 'You say "search the web" or switch on the globe.' },
    { a: 'api_ask', b: 'web', text: 'The web module searches and reads the top pages, public addresses only.' },
    { a: 'web', b: 'net', text: 'Only the search words leave your server, never your files.' },
    { a: 'api_ask', b: 'router', text: 'Web excerpts join your file excerpts and go to the router.' },
    { a: 'router', b: 'keys', text: 'A model is chosen and a key picked.' },
    { a: 'keys', b: 'or', text: 'The answer cites both your files and the sites, with links under it.' },
  ] },
  { id: 'mcp', label: 'Connect an app', color: '#a78bfa', hops: [
    { a: 'ui_mcp', b: 'api_mcp', text: 'Claude or another MCP app calls https://your-site/mcp.' },
    { a: 'ui_login', b: 'api_auth', text: 'First time: it is sent to the sign-in page. You enter the password in your browser.' },
    { a: 'api_auth', b: 'cfg', text: 'A token is issued and stored. It renews itself, so you sign in once.' },
    { a: 'api_mcp', b: 'search', text: 'Tools like search_documents and ask_documents run against your index.' },
    { a: 'search', b: 'db', text: 'Results come straight from the local database.' },
  ] },
  { id: 'voice', label: 'Analyse a voice', color: '#f59e0b', hops: [
    { a: 'ui_voice', b: 'api_voice', text: 'You record or upload a voice, choose the language (or Auto) and Low, Medium or High accuracy, and a background job starts.' },
    { a: 'api_voice', b: 'langid', text: 'The audio is cleaned. For Auto, the language is found by comparing what the Gujarati, Hindi and English models write.' },
    { a: 'langid', b: 'whisper', text: 'The model for that language and accuracy level transcribes it with timestamps, in pieces of at most 7 seconds. Gujarati is converted to Gujarati script.' },
    { a: 'api_voice', b: 'voice', text: 'The words are translated to English offline (NLLB-200). Pitch, loudness, pace and pauses are measured in windows of about 1.5 seconds and compared with the speaker\'s own average.' },
    { a: 'voice', b: 'keys', text: 'The AI model scores the sentiment of each sentence and writes the summary and action items (two AI calls at most; word lists are used if there is no key or the limit is reached).' },
    { a: 'voice', b: 'db', text: 'Tone and words are combined into an emotion per window. The report and a searchable transcript are saved with the recording.' },
  ] },
  { id: 'learn', label: 'Learn from answers', color: '#fbbf24', hops: [
    { a: 'api_ask', b: 'memory', text: 'After a grounded answer, a short note is made: question, answer, sources and date.' },
    { a: 'memory', b: 'db', text: 'The note is saved next to your documents (up to 500, newest kept).' },
    { a: 'api_set', b: 'memory', text: 'In Settings you can read, delete or switch off the notes at any time.' },
  ] },
]

const box = (n: N) => ({ x: LANES[n.lane].x + 14, y: ROW0 + n.row * ROWH, w: NW[n.lane], h: NH })
const byId = new Map(NODES.map((n) => [n.id, n]))

function edgePath(a: N, b: N) {
  const A = box(a), B = box(b)
  if (a.lane === b.lane) { const cx = A.x + A.w / 2; return A.y < B.y ? `M${cx} ${A.y + A.h} L${cx} ${B.y}` : `M${cx} ${A.y} L${cx} ${B.y + B.h}` }
  const right = B.x > A.x
  const x1 = right ? A.x + A.w : A.x, y1 = A.y + A.h / 2, x2 = right ? B.x : B.x + B.w, y2 = B.y + B.h / 2, d = Math.max(30, Math.abs(x2 - x1) / 2) * (right ? 1 : -1)
  return `M${x1} ${y1} C${x1 + d} ${y1} ${x2 - d} ${y2} ${x2} ${y2}`
}
const LANE_KEYS: Lane[] = ['ui', 'api', 'engine', 'data']

export function ArchDiagram() {
  const [hover, setHover] = useState<string | null>(null)
  const [sel, setSel] = useState<string>('ui_chat')
  const [sc, setSc] = useState(0)
  const [hop, setHop] = useState(0)
  const [playing, setPlaying] = useState(true)
  const scn = SCENARIOS[sc]

  // The tour: every hop stays lit for the same time, then the next tour starts.
  useEffect(() => {
    if (!playing) return
    const t = window.setTimeout(() => {
      if (hop + 1 < scn.hops.length) setHop(hop + 1)
      else { setSc((sc + 1) % SCENARIOS.length); setHop(0) }
    }, 2600)
    return () => window.clearTimeout(t)
  }, [playing, hop, sc, scn.hops.length])

  const cur = scn.hops[hop]
  const lit = useMemo(() => new Set(scn.hops.slice(0, hop + 1).flatMap((h) => [h.a, h.b])), [scn, hop])
  const litEdges = useMemo(() => new Set(scn.hops.slice(0, hop + 1).map((h) => h.a + '>' + h.b)), [scn, hop])
  const focus = hover ?? sel
  const linked = useMemo(() => {
    const s = new Set<string>([focus])
    EDGES.forEach(([a, b]) => { if (a === focus) s.add(b); if (b === focus) s.add(a) })
    return s
  }, [focus])
  const node = byId.get(sel)!
  const tellsTo = EDGES.filter(([a, b]) => a === sel || b === sel).map(([a, b]) => byId.get(a === sel ? b : a)!.title)
  const tour = playing && !hover

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-2" role="group" aria-label="Guided tours">
        <button type="button" onClick={() => setPlaying((p) => !p)} aria-label={playing ? 'Pause the tour' : 'Play the tour'} className="flex items-center gap-1.5 rounded-full border border-border bg-card px-3 py-1.5 text-xs font-medium hover:border-primary">
          {playing ? <Pause className="size-3.5" /> : <Play className="size-3.5" />}{playing ? 'Pause' : 'Play tour'}
        </button>
        {SCENARIOS.map((x, i) => (
          <button key={x.id} type="button" onClick={() => { setSc(i); setHop(0); setPlaying(true) }} aria-pressed={i === sc && playing}
            className="rounded-full border px-3 py-1.5 text-xs font-medium transition" style={{ borderColor: i === sc ? x.color : 'var(--color-border)', background: i === sc ? x.color + '22' : 'transparent', color: i === sc ? x.color : 'var(--color-muted-foreground)' }}>
            {x.label}
          </button>
        ))}
      </div>

      <svg viewBox="0 0 1000 742" role="group" aria-label="DocBrain architecture diagram. Select a block to see what it does." className="h-auto w-full select-none">
        <defs>
          <filter id="glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="4" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
          <filter id="glow2" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="2.4" /></filter>
          <pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="1" fill="var(--color-muted-foreground)" fillOpacity="0.22" /></pattern>
          {(Object.keys(LANES) as Lane[]).map((l) => (
            <marker key={l} id={`arr-${l}`} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9 z" fill={LANES[l].color} /></marker>
          ))}
          {(Object.keys(LANES) as Lane[]).map((l) => (
            <linearGradient key={l} id={`lane-${l}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={LANES[l].color} stopOpacity="0.16" /><stop offset="1" stopColor={LANES[l].color} stopOpacity="0.02" /></linearGradient>
          ))}
        </defs>
        <rect x={0} y={0} width={1000} height={742} fill="url(#dots)" />

        {LANE_KEYS.map((l) => (
          <g key={l}>
            <rect x={LANES[l].x} y={34} width={LANES[l].w} height={688} rx={18} fill={`url(#lane-${l})`} stroke={LANES[l].color} strokeOpacity={0.35} strokeDasharray="2 5" />
            <rect x={LANES[l].x + LANES[l].w / 2 - 52} y={43} width={104} height={24} rx={12} fill={LANES[l].color} fillOpacity={0.14} />
            <text x={LANES[l].x + LANES[l].w / 2} y={59} textAnchor="middle" fontSize="11" fontWeight="700" letterSpacing="2.5" fill={LANES[l].color}>{LANES[l].label}</text>
          </g>
        ))}

        {/* connections: faint base line, moving dashes and one small packet each; tour hops glow and carry a comet */}
        {EDGES.map(([a, b], i) => {
          const A = byId.get(a)!, B = byId.get(b)!, d = edgePath(A, B), color = LANES[A.lane].color
          const inTour = tour && (litEdges.has(a + '>' + b) || litEdges.has(b + '>' + a))
          const now = tour && ((cur.a === a && cur.b === b) || (cur.a === b && cur.b === a))
          const on = tour ? inTour : a === focus || b === focus
          const op = tour ? (inTour ? 1 : 0.1) : (hover || sel ? (on ? 1 : 0.12) : 0.7)
          const sd = 2.6 + (i % 4) * 0.5
          return (
            <g key={a + b} opacity={op} style={{ transition: 'opacity .5s' }}>
              <path d={d} fill="none" stroke={color} strokeOpacity={0.18} strokeWidth={on ? 5 : 3} />
              <path d={d} fill="none" stroke={color} strokeWidth={on ? 2.4 : 1.4} markerEnd={`url(#arr-${A.lane})`} className="flow-dash" />
              {now && <path d={d} fill="none" stroke={scn.color} strokeWidth={5} strokeOpacity={0.55} filter="url(#glow2)" />}
              <circle r={on ? 4 : 3} fill={color} className="flow-dot"><animateMotion dur={`${sd}s`} begin={`${-(i % 5)}s`} repeatCount="indefinite" path={d} /></circle>
              {now && [0, 1, 2, 3].map((k) => (
                <circle key={hop + '-' + sc + '-' + k} r={7 - k * 1.5} fill={scn.color} fillOpacity={1 - k * 0.24} filter={k === 0 ? 'url(#glow)' : undefined}>
                  <animateMotion dur="1.7s" begin={`${k * 0.07}s`} repeatCount="indefinite" path={d} keyPoints={A.id === cur.a ? '0;1' : '1;0'} keyTimes="0;1" calcMode="linear" />
                </circle>
              ))}
            </g>
          )
        })}

        {NODES.map((n) => {
          const b = box(n), c = LANES[n.lane].color
          const active = tour ? (n.id === cur.a || n.id === cur.b) : n.id === sel
          const dim = tour ? !lit.has(n.id) : !linked.has(n.id)
          const Icon = n.icon
          return (
            <g key={n.id} role="button" tabIndex={0} aria-label={`${n.title}: ${n.sub}`} aria-pressed={n.id === sel} onMouseEnter={() => setHover(n.id)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(n.id)} onBlur={() => setHover(null)}
              onClick={() => { setSel(n.id); setPlaying(false) }} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setSel(n.id); setPlaying(false) } }}
              className="cursor-pointer outline-none" opacity={dim ? 0.35 : 1} style={{ transition: 'opacity .5s' }} filter={active || n.id === hover ? 'url(#glow)' : undefined}>
              {active && (
                <rect x={b.x} y={b.y} width={b.w} height={b.h} rx={12} fill="none" stroke={tour ? scn.color : c} strokeWidth={2}>
                  <animate attributeName="stroke-opacity" values="0.9;0" dur="1.6s" repeatCount="indefinite" />
                  <animate attributeName="stroke-width" values="2;12" dur="1.6s" repeatCount="indefinite" />
                </rect>
              )}
              <rect x={b.x} y={b.y} width={b.w} height={b.h} rx={12} fill="var(--color-card)" stroke={tour && active ? scn.color : c} strokeWidth={active ? 2.2 : 1.2} strokeOpacity={active ? 1 : 0.6} />
              <rect x={b.x} y={b.y} width={b.w} height={b.h} rx={12} fill={c} fillOpacity={active ? 0.14 : 0.05} />
              <rect x={b.x} y={b.y + 10} width={4} height={b.h - 20} rx={2} fill={c} />
              <circle cx={b.x + 30} cy={b.y + b.h / 2} r={16} fill={c} fillOpacity={0.15} />
              <Icon x={b.x + 20} y={b.y + b.h / 2 - 10} width={20} height={20} stroke={c} strokeWidth={2} />
              <text x={b.x + 54} y={b.y + 23} fontSize="13" fontWeight="600" fill="var(--color-foreground)">{n.title}</text>
              <text x={b.x + 54} y={b.y + 40} fontSize="10.5" fill="var(--color-muted-foreground)">{n.sub}</text>
              <circle cx={b.x + b.w - 10} cy={b.y + 10} r={3} fill={c}><animate attributeName="opacity" values="1;0.25;1" dur={`${2.2 + (n.row % 3) * 0.6}s`} repeatCount="indefinite" /></circle>
            </g>
          )
        })}
        <text x={500} y={734} textAnchor="middle" fontSize="11" fill="var(--color-muted-foreground)">{tour ? 'Guided tour · hover or click any block to take over' : 'Hover to trace the connections · click a block for details · or play a tour'}</text>
      </svg>

      {tour ? (
        <div className="mt-3 grid gap-3 rounded-xl border p-4 sm:grid-cols-[1fr_auto]" style={{ borderColor: scn.color + '80', background: scn.color + '12' }} aria-live="polite">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider" style={{ color: scn.color }}>{scn.label} · step {hop + 1} of {scn.hops.length}</p>
            <h3 className="mt-1 flex flex-wrap items-center gap-2 text-lg font-semibold">{byId.get(cur.a)!.title}<span style={{ color: scn.color }}>→</span>{byId.get(cur.b)!.title}</h3>
            <p className="mt-1 text-sm">{cur.text}</p>
            <div className="mt-3 flex gap-1.5" aria-hidden="true">{scn.hops.map((_, i) => <span key={i} className="h-1.5 flex-1 rounded-full transition-colors" style={{ background: i <= hop ? scn.color : 'var(--color-border)' }} />)}</div>
          </div>
          <p className="self-start rounded-md bg-background/60 px-2 py-1 text-xs" style={{ color: scn.color }}>{byId.get(cur.b)!.where}</p>
        </div>
      ) : (
        <div className="mt-3 grid gap-3 rounded-xl border p-4 sm:grid-cols-[1fr_auto]" style={{ borderColor: LANES[node.lane].color + '80', background: LANES[node.lane].color + '12' }} aria-live="polite">
          <div>
            <h3 className="flex items-center gap-2 text-lg font-semibold"><node.icon className="size-5" style={{ color: LANES[node.lane].color }} />{node.title}<span className="text-sm font-normal text-muted-foreground">{node.sub}</span></h3>
            <p className="mt-1 text-sm">{node.desc}</p>
            {!!tellsTo.length && <p className="mt-2 text-xs text-muted-foreground">Connected to: {tellsTo.join(' · ')}</p>}
          </div>
          <p className={cn('self-start rounded-md bg-background/60 px-2 py-1 text-xs')} style={{ color: LANES[node.lane].color }}>{node.where}</p>
        </div>
      )}
    </div>
  )
}
