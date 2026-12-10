import { Bot, Brain, Database, FileDown, FolderTree, Globe, History, KeyRound, LayoutDashboard, LogIn, MessageSquare, Mic, Route, Search, Settings, ShieldCheck, Sparkles, Upload, Server, FileText, HardDrive, Gauge, type LucideIcon } from 'lucide-react'
import { useMemo, useState } from 'react'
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
  { id: 'ui_chat', lane: 'ui', row: 1, title: 'Chat', sub: 'Thinking, streaming, web', icon: MessageSquare, desc: 'Ask about all documents or any mix of folders and files (nested picker). You watch the steps it takes, then the answer types out with source badges, tables, KPI cards, charts and downloads. Globe button adds web search; Up arrow recalls your last message; the undo icon rewinds the chat to any message; voice dictation types as you speak.', where: 'Chat.tsx, Thinking.tsx, Rich.tsx, useDictation.ts' },
  { id: 'ui_view', lane: 'ui', row: 2, title: 'Viewer', sub: 'Original-format preview', icon: LayoutDashboard, desc: 'Plays video and audio, shows PDFs and images, renders CSV and Excel as tables, slides as cards, and formats JSON and text.', where: 'Viewer.tsx, preview.py' },
  { id: 'ui_set', lane: 'ui', row: 3, title: 'Settings', sub: 'Keys, memory, MCP, activity', icon: Settings, desc: 'Add several OpenRouter keys (show or hide them), choose auto or fixed model, 20 themes and 10 fonts, read or clear what DocBrain has learned, copy the MCP connection commands, and see what is stored and how it is used.', where: 'SettingsPage.tsx, MemorySection, McpSection, ActivitySection' },
  { id: 'ui_hist', lane: 'ui', row: 4, title: 'Chat history', sub: 'Saved in your browser', icon: History, desc: 'Every conversation is kept in this browser (localStorage): search, rename, delete. The server only sees a question while it is being answered.', where: 'ChatHistory.tsx, lib/chats.ts' },
  { id: 'ui_mcp', lane: 'ui', row: 5, title: 'AI assistants', sub: 'Claude and others via MCP', icon: Bot, desc: 'Claude Code, Claude Desktop or any MCP app connects to https://your-site/mcp. A browser sign-in page opens once; after you enter the password the connection completes by itself.', where: 'backend/app/mcp_tools.py' },
  { id: 'ui_login', lane: 'ui', row: 6, title: 'Sign-in page', sub: 'Password, cookie', icon: LogIn, desc: 'On a public server the site shows a sign-in page. One password (DOCBRAIN_PASSWORD) opens it, and a 30-day cookie keeps you signed in. Locally there is no password.', where: 'auth.py' },

  { id: 'api_up', lane: 'api', row: 0, title: 'Upload', sub: 'POST /api/upload', icon: Upload, desc: 'Checks the 50 MB limit and file type, then hands the file to the parsers and stores the original.', where: 'main.py' },
  { id: 'api_ask', lane: 'api', row: 1, title: 'Ask (stream)', sub: 'POST /api/ask/stream', icon: Sparkles, desc: 'Understands the question, finds the best chunks (plus memory and, if asked, the web), picks a model, and streams step, token and done events back as server-sent events.', where: 'main.py, ai.py' },
  { id: 'api_doc', lane: 'api', row: 2, title: 'Documents', sub: 'Folders, preview, file', icon: FileText, desc: 'List, move, copy, rename and delete documents and folders. Serves previews and the original file with range requests so media can seek.', where: 'main.py, preview.py' },
  { id: 'api_set', lane: 'api', row: 3, title: 'Settings, memory, activity', sub: 'Keys, notes, logs', icon: Gauge, desc: 'Key pool management, token budget, live usage, memory notes, the MCP switch and the activity log with its tracking switch.', where: 'main.py, settings.py' },
  { id: 'api_exp', lane: 'api', row: 4, title: 'Export', sub: 'POST /api/export', icon: FileDown, desc: 'Builds real downloadable files from an answer: xlsx and csv by default, plus docx, pptx, pdf, html, md and txt on request, with tables, KPI and chart blocks.', where: 'export.py' },
  { id: 'api_mcp', lane: 'api', row: 5, title: 'MCP endpoint', sub: '/mcp (HTTP) and stdio', icon: Server, desc: 'Nine tools: list_folders, list_documents, search_documents, read_document, ask_documents, document_insights, search_memory, web_search and ingest_file. Same tools over the web address and the local stdio server.', where: 'mcp_tools.py, mcp_server.py' },
  { id: 'api_auth', lane: 'api', row: 6, title: 'Sign-in and OAuth', sub: '/login, /oauth/*', icon: ShieldCheck, desc: 'Checks the cookie, a bearer token or the password on every request. For MCP apps it offers OAuth with PKCE: the app registers itself, sends you to the sign-in page, and receives a token that renews itself.', where: 'auth.py' },

  { id: 'parse', lane: 'engine', row: 0, title: 'Parsers', sub: 'PDF, Office, sheets, OCR', icon: FileText, desc: 'One reader per format: PDF, Word, PowerPoint, Excel, CSV, JSON, text and images (OCR) become searchable text.', where: 'parsers.py' },
  { id: 'whisper', lane: 'engine', row: 1, title: 'Whisper worker', sub: 'Audio and video to text', icon: Mic, desc: 'Speech-to-text in a separate long-lived process (the model is loaded once), so a native crash can never take the API down and dictation finishes in about a second.', where: 'whisper_worker.py, live_stt.py' },
  { id: 'search', lane: 'engine', row: 2, title: 'Search', sub: 'FTS5, typos, file names', icon: Search, desc: 'Full-text search over chunks with stemming and typo repair. Rare question words and matching file names count more than repeated common words, and chosen files are used even when no word matches.', where: 'store.py' },
  { id: 'router', lane: 'engine', row: 3, title: 'Model router', sub: 'Picks the best model', icon: Route, desc: 'Classifies the question (vision, long context, complex) and prefers free, efficient models. Temperature 0 and a fixed seed keep answers repeatable.', where: 'router.py' },
  { id: 'keys', lane: 'engine', row: 4, title: 'Key pool', sub: 'Failover and cooldown', icon: KeyRound, desc: 'Rotates keys on 429, 401, 402 or 403, and skips to the next model on model errors or empty replies, before the first token.', where: 'settings.py, ai.py' },
  { id: 'memory', lane: 'engine', row: 5, title: 'Memory', sub: 'Learns from answers', icon: Brain, desc: 'After a grounded answer it keeps a short note (question, answer, sources, date). New chats on related topics get the note as extra, dated context. Not used when you limit a chat to chosen files. Switch off or delete in Settings.', where: 'store.py (mem_*), main.py' },
  { id: 'web', lane: 'engine', row: 6, title: 'Web search', sub: 'Free, no key', icon: Globe, desc: 'When you say "search the web" or turn on the globe, it searches DuckDuckGo (Wikipedia as backup), reads the top pages safely (public addresses only) and adds them as extra excerpts. Links appear under the answer.', where: 'web.py' },

  { id: 'db', lane: 'data', row: 0, title: 'SQLite + FTS5', sub: 'Documents, chunks, notes', icon: Database, desc: 'Documents, chunks, memory notes and the activity log live in one local database. No cloud database.', where: 'docbrain.db' },
  { id: 'files', lane: 'data', row: 1, title: 'Original files', sub: 'For the viewer', icon: HardDrive, desc: 'The uploaded originals, kept so the viewer can show tables, play media and offer downloads.', where: 'backend/uploads/' },
  { id: 'cfg', lane: 'data', row: 3, title: 'Settings and tokens', sub: 'Keys, counters, OAuth', icon: Gauge, desc: 'Your keys, preferences, per-key token counters and connected-app tokens. On a server all of it sits on one persistent volume (/data).', where: 'settings.json, usage.json, oauth.json' },
  { id: 'or', lane: 'ai', row: 4, title: 'OpenRouter', sub: 'AI models', icon: Sparkles, desc: 'The AI service. Only your question and the matching text snippets are sent.', where: 'openrouter.ai' },
  { id: 'net', lane: 'ai', row: 5, title: 'The web', sub: 'Only when asked', icon: Globe, desc: 'Reached only for a web search, with just the search words. Nothing from your files is sent.', where: 'duckduckgo.com, wikipedia.org' },
]
const EDGES: [string, string][] = [
  ['ui_data', 'api_up'], ['ui_chat', 'api_ask'], ['ui_view', 'api_doc'], ['ui_set', 'api_set'], ['ui_mcp', 'api_mcp'], ['ui_chat', 'api_exp'], ['ui_login', 'api_auth'],
  ['api_up', 'parse'], ['parse', 'whisper'], ['api_ask', 'search'], ['api_ask', 'router'], ['api_ask', 'memory'], ['api_ask', 'web'], ['api_doc', 'search'], ['api_set', 'keys'], ['api_set', 'memory'], ['api_mcp', 'search'], ['api_mcp', 'web'], ['api_auth', 'cfg'],
  ['parse', 'db'], ['parse', 'files'], ['search', 'db'], ['memory', 'db'], ['router', 'keys'], ['keys', 'or'], ['keys', 'cfg'], ['web', 'net'],
]

const box = (n: N) => ({ x: LANES[n.lane].x + 14, y: ROW0 + n.row * ROWH, w: NW[n.lane], h: NH })
const byId = new Map(NODES.map((n) => [n.id, n]))

function edgePath(a: N, b: N) {
  const A = box(a), B = box(b)
  if (a.lane === b.lane) { const cx = A.x + A.w / 2; return A.y < B.y ? `M${cx} ${A.y + A.h} L${cx} ${B.y}` : `M${cx} ${A.y} L${cx} ${B.y + B.h}` }
  const x1 = A.x + A.w, y1 = A.y + A.h / 2, x2 = B.x, y2 = B.y + B.h / 2, d = Math.max(30, (x2 - x1) / 2)
  return `M${x1} ${y1} C${x1 + d} ${y1} ${x2 - d} ${y2} ${x2} ${y2}`
}

export function ArchDiagram() {
  const [hover, setHover] = useState<string | null>(null)
  const [sel, setSel] = useState<string>('ui_chat')
  const focus = hover ?? sel
  const linked = useMemo(() => {
    const s = new Set<string>([focus])
    EDGES.forEach(([a, b]) => { if (a === focus) s.add(b); if (b === focus) s.add(a) })
    return s
  }, [focus])
  const node = byId.get(sel)!
  const tellsTo = EDGES.filter(([a, b]) => a === sel || b === sel).map(([a, b]) => byId.get(a === sel ? b : a)!.title)

  return (
    <div>
      <svg viewBox="0 0 1000 600" role="group" aria-label="DocBrain architecture diagram. Select a block to see what it does." className="h-auto w-full select-none">
        <defs>
          <filter id="glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="4" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
        </defs>
        {(['ui', 'api', 'engine', 'data'] as Lane[]).map((l) => (
          <g key={l}>
            <rect x={LANES[l].x} y={34} width={LANES[l].w} height={546} rx={18} fill={LANES[l].color} fillOpacity={0.06} stroke={LANES[l].color} strokeOpacity={0.35} strokeDasharray="2 5" />
            <text x={LANES[l].x + LANES[l].w / 2} y={62} textAnchor="middle" fontSize="12" fontWeight="700" letterSpacing="3" fill={LANES[l].color}>{LANES[l].label}</text>
          </g>
        ))}

        {EDGES.map(([a, b], i) => {
          const A = byId.get(a)!, B = byId.get(b)!, d = edgePath(A, B), on = a === focus || b === focus, color = LANES[A.lane].color
          return (
            <g key={a + b} opacity={hover || sel ? (on ? 1 : 0.12) : 0.7} style={{ transition: 'opacity .25s' }}>
              <path d={d} fill="none" stroke={color} strokeWidth={on ? 2.4 : 1.4} className="flow-dash" />
              <circle r={on ? 4 : 3} fill={color} className="flow-dot"><animateMotion dur={`${2.6 + (i % 4) * 0.5}s`} begin={`${-(i % 5)}s`} repeatCount="indefinite" path={d} /></circle>
            </g>
          )
        })}

        {NODES.map((n) => {
          const b = box(n), c = LANES[n.lane].color, active = n.id === sel, dim = !linked.has(n.id)
          const Icon = n.icon
          return (
            <g key={n.id} role="button" tabIndex={0} aria-label={`${n.title}: ${n.sub}`} aria-pressed={active} onMouseEnter={() => setHover(n.id)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(n.id)} onBlur={() => setHover(null)}
              onClick={() => setSel(n.id)} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setSel(n.id) } }}
              className="cursor-pointer outline-none" opacity={dim ? 0.4 : 1} style={{ transition: 'opacity .25s' }} filter={active || n.id === hover ? 'url(#glow)' : undefined}>
              <rect x={b.x} y={b.y} width={b.w} height={b.h} rx={12} fill="var(--color-card)" stroke={c} strokeWidth={active ? 2.2 : 1.2} strokeOpacity={active ? 1 : 0.6} />
              <rect x={b.x} y={b.y + 10} width={4} height={b.h - 20} rx={2} fill={c} />
              <circle cx={b.x + 30} cy={b.y + b.h / 2} r={16} fill={c} fillOpacity={0.15} />
              <Icon x={b.x + 20} y={b.y + b.h / 2 - 10} width={20} height={20} stroke={c} strokeWidth={2} />
              <text x={b.x + 54} y={b.y + 23} fontSize="13" fontWeight="600" fill="var(--color-foreground)">{n.title}</text>
              <text x={b.x + 54} y={b.y + 40} fontSize="10.5" fill="var(--color-muted-foreground)">{n.sub}</text>
            </g>
          )
        })}
        <text x={500} y={592} textAnchor="middle" fontSize="11" fill="var(--color-muted-foreground)">Hover to trace the connections · click a block for details</text>
      </svg>

      <div className="mt-3 grid gap-3 rounded-xl border p-4 sm:grid-cols-[1fr_auto]" style={{ borderColor: LANES[node.lane].color + '80', background: LANES[node.lane].color + '12' }} aria-live="polite">
        <div>
          <h3 className="flex items-center gap-2 text-lg font-semibold"><node.icon className="size-5" style={{ color: LANES[node.lane].color }} />{node.title}<span className="text-sm font-normal text-muted-foreground">{node.sub}</span></h3>
          <p className="mt-1 text-sm">{node.desc}</p>
          {!!tellsTo.length && <p className="mt-2 text-xs text-muted-foreground">Connected to: {tellsTo.join(' · ')}</p>}
        </div>
        <p className={cn('self-start rounded-md bg-background/60 px-2 py-1 text-xs')} style={{ color: LANES[node.lane].color }}>{node.where}</p>
      </div>
    </div>
  )
}
