import { AudioLines, Brain, CheckCircle2, Cloud, Languages, Database, Eye, FileSearch, FileText, FolderInput, Globe, HardDrive, KeyRound, Layers, ListChecks, LogIn, MessageSquare, Plug, Route, Send, Server, ShieldCheck, Sparkles, Workflow, Zap } from 'lucide-react'
import { ArchDiagram } from '@/components/ArchDiagram'
import { Pipeline, type Step } from '@/components/Pipeline'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { STEPS } from '@/lib/flow'

const INGEST: Step[] = [
  { icon: FolderInput, title: 'Drop or attach', text: 'Data sources, the chat clip, paste or drag anywhere.' },
  { icon: ShieldCheck, title: 'Validate', text: 'Supported type and under 50 MB, or a clear error.' },
  { icon: FileSearch, title: 'Extract text', text: 'Per-format readers, OCR for images, Whisper for audio and video.' },
  { icon: Layers, title: 'Chunk and index', text: 'Split into chunks and added to the SQLite FTS5 index.' },
  { icon: HardDrive, title: 'Keep the original', text: 'Stored for the viewer, downloads and vision models.' },
  { icon: CheckCircle2, title: 'Ready', text: 'Shows in Data sources and in every answer.' },
]
const ASK: Step[] = [
  { icon: MessageSquare, title: 'You ask', text: 'Typed, pasted or dictated. Scope it to folders and files, and switch on the globe to include the web.' },
  { icon: FileSearch, title: 'Understand and retrieve', text: 'Filler words dropped, typos repaired, short follow-ups joined to the last question. Finds file excerpts, matching file names and related memory notes.' },
  { icon: Globe, title: 'Search the web (optional)', text: 'Only if you ask or the globe is on: top pages are read and added as extra excerpts.' },
  { icon: Route, title: 'Route', text: 'The router prefers free, efficient models and ranks them for vision, length and complexity.' },
  { icon: Eye, title: 'Show the thinking', text: 'Each step appears for the same short moment: understand, search, read, write.' },
  { icon: Zap, title: 'Stream and render', text: 'The answer types out at a steady pace with source badges, tables, KPI cards, charts and a download card when you ask for a file.' },
  { icon: Brain, title: 'Remember', text: 'A short note of the answer is kept so related questions in new chats start from it.' },
]
const VOICE: Step[] = [
  { icon: AudioLines, title: 'Record or upload', text: 'Speak in the app or add an audio or video file. Choose Hindi, Gujarati, English or let it detect the language.' },
  { icon: FileSearch, title: 'Transcribe', text: 'Whisper writes the words with timestamps. Gujarati arrives in Devanagari letters and is converted to Gujarati script.' },
  { icon: Languages, title: 'Translate', text: 'The AI model tidies the spelling and translates to English (Whisper does it if there is no key).' },
  { icon: Zap, title: 'Measure the voice', text: 'Pitch, loudness, pace and pauses are measured for each segment against the speaker\'s own average.' },
  { icon: Brain, title: 'Combine with the words', text: 'Tone and the sentiment of the words become one emotion per segment. Places where they disagree are flagged.' },
  { icon: Sparkles, title: 'Report', text: 'Timeline, summary, action items, bilingual transcript, export, and a searchable copy saved to your library.' },
]
const CONNECT: Step[] = [
  { icon: Plug, title: 'Add the address', text: 'In Claude Code, Claude Desktop or any MCP app, add https://your-site/mcp.' },
  { icon: ShieldCheck, title: 'App is told to sign in', text: 'The server answers 401 and points to its sign-in details (OAuth discovery).' },
  { icon: LogIn, title: 'Browser sign-in page', text: 'A DocBrain page opens showing which app is asking. You enter the password and allow it.' },
  { icon: KeyRound, title: 'Token issued', text: 'A one-time code is swapped for a token that renews itself (PKCE), kept in oauth.json.' },
  { icon: Sparkles, title: 'Tools available', text: 'search, read and ask your documents, search memory and search the web from the other app.' },
]
const HOST: Step[] = [
  { icon: Cloud, title: 'Build', text: 'Dokploy builds the app (Nixpacks or the Dockerfile) from GitHub: the React app is compiled and served by the API.' },
  { icon: Server, title: 'One server, one port', text: 'FastAPI serves the website, the API and /mcp together on port 8000 behind HTTPS.' },
  { icon: HardDrive, title: 'One data volume', text: 'Database, uploaded files, keys, tokens and the speech model live on /data and survive redeploys.' },
  { icon: ShieldCheck, title: 'Password gate', text: 'DOCBRAIN_PASSWORD turns on the sign-in page. Without it the app is open, which is only right for local use.' },
]

export function HowItWorks({ onGo }: { onGo: (tab: 'chat' | 'data') => void }) {
  return (
    <div className="mx-auto max-w-6xl space-y-5 pb-8">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold"><Workflow className="size-6 text-accent" /><span className="gradient-text">How DocBrain works</span></h1>
        <p className="text-sm text-muted-foreground">The architecture, the flow of your data, and what each part does. It runs on your computer or your own server. Only your question and the matching snippets go to the AI, and the web is searched only when you ask.</p>
      </div>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><Database className="size-4 text-accent" />Architecture map</CardTitle></CardHeader>
        <CardContent><ArchDiagram /></CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><Send className="size-4 text-accent" />Flow 1 · From file to searchable knowledge</CardTitle></CardHeader>
        <CardContent><Pipeline steps={INGEST} color="#34d399" note="If a file is too large or an unsupported type, nothing is stored and you get a clear message. Legacy .doc and .ppt need converting to .docx or .pptx first." /></CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><ListChecks className="size-4 text-accent" />Flow 2 · From question to streamed answer</CardTitle></CardHeader>
        <CardContent><Pipeline steps={ASK} color="#22d3ee" note="Failover: if a key is rate-limited or rejected the next key is used, and if a model errors or returns nothing the next model is tried, all before the first word is shown. Answers aim for at least 50 words with the relevant data points, unless you ask for a short one." /></CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><AudioLines className="size-4 text-accent" />Flow 3 · From a voice to insight (Hindi, Gujarati, English)</CardTitle></CardHeader>
        <CardContent><Pipeline steps={VOICE} color="#f59e0b" note="The tone of voice is an estimate from the audio, not a clinical measure. Questions in Hindi or Gujarati also work over English documents: the question is translated for the search and answered in your language." /></CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><Plug className="size-4 text-accent" />Flow 4 · Connecting another AI app (MCP and sign-in)</CardTitle></CardHeader>
        <CardContent><Pipeline steps={CONNECT} color="#f472b6" note="Prefer a script? Send Authorization: Bearer <password> instead. Settings > MCP has copy-ready commands and a switch to turn MCP off." /></CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><Server className="size-4 text-accent" />Flow 5 · Running it on a server</CardTitle></CardHeader>
        <CardContent><Pipeline steps={HOST} color="#fbbf24" note="Your PC and the server are two separate copies with separate data. Settings > Data & activity shows what the copy you are looking at has stored." /></CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><FileText className="size-4 text-accent" />{STEPS.length} steps explained</CardTitle></CardHeader>
        <CardContent>
          <ol className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3" aria-label="Steps">
            {STEPS.map((s) => (
              <li key={s.n} className="flex gap-3 rounded-xl border border-border bg-muted/30 p-3">
                <span className="grid size-8 shrink-0 place-items-center rounded-full bg-primary text-sm font-bold text-primary-foreground">{s.n}</span>
                <div className="min-w-0 space-y-1"><h2 className="font-semibold">{s.title}</h2><p className="text-sm text-muted-foreground">{s.text}</p><p className="truncate text-xs text-accent">{s.where}</p></div>
              </li>
            ))}
          </ol>
        </CardContent>
      </Card>

      <div className="flex flex-wrap gap-2">
        <button onClick={() => onGo('data')} className="rounded-lg bg-primary px-4 py-2 text-sm text-primary-foreground">Import data</button>
        <button onClick={() => onGo('chat')} className="rounded-lg border border-border px-4 py-2 text-sm hover:bg-muted">Try the chat</button>
      </div>
    </div>
  )
}
