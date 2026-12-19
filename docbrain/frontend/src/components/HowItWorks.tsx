import { AudioLines, Bot, Brain, CheckCircle2, Cloud, Languages, Database, Eye, FileSearch, FileText, FolderInput, HardDrive, KeyRound, Layers, ListChecks, LogIn, MessageSquare, Mic, Plug, Route, Send, Server, ShieldCheck, Sparkles, Workflow, Zap } from 'lucide-react'
import { ArchDiagram } from '@/components/ArchDiagram'
import { Inventory } from '@/components/Inventory'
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
  { icon: Bot, title: 'About me, or about your files?', text: 'Greetings and questions about DocBrain itself ("which languages do you speak?") skip the search and are answered directly. Everything else continues.' },
  { icon: Languages, title: 'Understand', text: 'A Hindi or Gujarati question is translated offline (NLLB, no AI call). Filler words dropped, typos repaired, short follow-ups joined to the last question.' },
  { icon: FileSearch, title: 'Retrieve', text: 'Best file excerpts (full-text search, file names count), analysed voice recordings for tone questions, up to 2 related memory notes, and web pages if asked.' },
  { icon: Route, title: 'Route', text: 'The router ranks up to 5 free, efficient models for vision, length and complexity. The key pool picks a key.' },
  { icon: Eye, title: 'Show the thinking', text: 'Each step appears for the same short moment: understand, search, read, write.' },
  { icon: Zap, title: 'One AI call, streamed', text: 'The AI gets the rules, the last 4 messages, the excerpts and your question, with no tools. The answer types out with source badges, tables, KPI cards, charts and a download card when you ask for a file.' },
  { icon: Brain, title: 'Remember', text: 'A short note of the answer is kept so related questions in new chats start from it.' },
]
const DICTATE: Step[] = [
  { icon: Mic, title: 'Speak', text: 'Press the microphone and speak. A banner warns if nothing is heard; clear messages explain a blocked or busy microphone.' },
  { icon: Zap, title: 'Clean the audio', text: 'On the server: hum removed, quiet speech raised to a normal level, silence detected. No AI call.' },
  { icon: Languages, title: 'Find the language', text: 'If you picked a language that is used. On Auto, the Gujarati, Hindi and English models each write the start of the recording and the words they write decide. Whisper alone called short Gujarati "Hindi".' },
  { icon: AudioLines, title: 'Transcribe', text: 'The model made for that language writes the text. Long speech is cut into pieces of at most 7 seconds at pauses, so the last words are never lost.' },
  { icon: CheckCircle2, title: 'Text appears', text: 'The words land in the box. "Heard as Gujarati. Not right?" lets you read the same recording again as another language. You can edit before sending.' },
]
const VOICE: Step[] = [
  { icon: AudioLines, title: 'Record or upload', text: 'Speak in the app (choose the microphone) or add an audio or video file. Choose the language or Auto, and Low, Medium or High accuracy.' },
  { icon: Languages, title: 'Clean and find the language', text: 'Hum removed, quiet speech raised. On Auto the language is decided by what the Gujarati, Hindi and English models write.' },
  { icon: FileSearch, title: 'Transcribe', text: 'The speech model for that language and level writes the words with timestamps, in pieces of at most 7 seconds. Gujarati is converted to Gujarati script.' },
  { icon: Languages, title: 'Translate', text: 'Offline NLLB-200 translates to English (English words spelled in native letters are restored first).' },
  { icon: Zap, title: 'Measure the voice', text: 'Pitch, loudness, pace and pauses are measured in windows of about 1.5 seconds against the speaker\'s own average.' },
  { icon: Brain, title: 'Combine with the words', text: 'Tone and the sentiment of the words (word list plus AI scoring) become one emotion per window. Places where they disagree are flagged.' },
  { icon: Sparkles, title: 'Report', text: 'Timeline, summary and action items (one AI call), bilingual transcript, export, and a searchable copy saved to your library.' },
]
const CONNECT: Step[] = [
  { icon: Plug, title: 'Add the address', text: 'In Claude Code, Claude Desktop or any MCP app, add https://your-site/mcp.' },
  { icon: ShieldCheck, title: 'App is told to sign in', text: 'The server answers 401 and points to its sign-in details (OAuth discovery).' },
  { icon: LogIn, title: 'Browser sign-in page', text: 'A DocBrain page opens showing which app is asking. You enter the password and allow it.' },
  { icon: KeyRound, title: 'Token issued', text: 'A one-time code is swapped for a token that renews itself (PKCE), kept in oauth.json.' },
  { icon: Sparkles, title: 'Ten tools available', text: 'list folders and files, search, read and ask your documents, get insights, search memory and the web, add a file and read a voice report from the other app.' },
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
        <p className="text-sm text-muted-foreground">The architecture, every flow, and every model and tool used. It runs on your computer or your own server. Only your question and the matching snippets go to the AI, and the web is searched only when you ask.</p>
      </div>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><Database className="size-4 text-accent" />Architecture map</CardTitle></CardHeader>
        <CardContent><ArchDiagram /></CardContent>
      </Card>

      <Inventory />

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><Send className="size-4 text-accent" />Flow 1 · From file to searchable knowledge</CardTitle></CardHeader>
        <CardContent><Pipeline steps={INGEST} color="#34d399" note="If a file is too large or an unsupported type, nothing is stored and you get a clear message. Legacy .doc and .ppt need converting to .docx or .pptx first." /></CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><ListChecks className="size-4 text-accent" />Flow 2 · From question to streamed answer</CardTitle></CardHeader>
        <CardContent><Pipeline steps={ASK} color="#22d3ee" note="Failover: if a key is rate-limited or rejected the next key is used, and if a model errors or returns nothing the next model is tried, all before the first word is shown. Answers aim for at least 50 words with the relevant data points, unless you ask for a short one." /></CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><Mic className="size-4 text-accent" />Flow 3 · Speaking to the chat (dictation)</CardTitle></CardHeader>
        <CardContent><Pipeline steps={DICTATE} color="#38bdf8" note="Dictation is text only: nothing is saved and no AI model is used, so it never runs into a daily limit. Short Gujarati questions take about 10 seconds on a small server; a bigger server runs the same models faster." /></CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><AudioLines className="size-4 text-accent" />Flow 4 · From a voice to insight (English, Hindi, Gujarati, Marathi)</CardTitle></CardHeader>
        <CardContent><Pipeline steps={VOICE} color="#f59e0b" note="The tone of voice is an estimate from the audio, not a clinical measure. Questions in Hindi or Gujarati also work over English documents: the question is translated for the search and answered in your language." /></CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><Plug className="size-4 text-accent" />Flow 5 · Connecting another AI app (MCP and sign-in)</CardTitle></CardHeader>
        <CardContent><Pipeline steps={CONNECT} color="#f472b6" note="Prefer a script? Send Authorization: Bearer <password> instead. Settings > MCP has copy-ready commands and a switch to turn MCP off." /></CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><Server className="size-4 text-accent" />Flow 6 · Running it on a server</CardTitle></CardHeader>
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
