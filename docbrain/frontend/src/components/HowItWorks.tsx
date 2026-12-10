import { Brain, CheckCircle2, Database, FileSearch, FileText, FolderInput, HardDrive, Layers, ListChecks, MessageSquare, Route, Send, ShieldCheck, Sparkles, Workflow, Zap } from 'lucide-react'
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
  { icon: MessageSquare, title: 'You ask', text: 'Typed, pasted or dictated, optionally scoped to a folder.' },
  { icon: FileSearch, title: 'Retrieve', text: 'FTS5 finds the best matching chunks: the sources.' },
  { icon: Route, title: 'Route', text: 'The router ranks models for vision, length and complexity.' },
  { icon: Brain, title: 'Call the model', text: 'Question plus sources go to OpenRouter with key 1.' },
  { icon: Zap, title: 'Stream', text: 'Tokens arrive live over server-sent events.' },
  { icon: Sparkles, title: 'Render', text: 'Markdown, tables, KPIs, charts, diagrams, downloadable files.' },
]

export function HowItWorks({ onGo }: { onGo: (tab: 'chat' | 'data') => void }) {
  return (
    <div className="mx-auto max-w-6xl space-y-5 pb-8">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold"><Workflow className="size-6 text-accent" /><span className="gradient-text">How DocBrain works</span></h1>
        <p className="text-sm text-muted-foreground">The architecture, the flow of your data, and what each part does. Everything runs on your computer; only the matching text snippets go to the AI.</p>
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
        <CardContent><Pipeline steps={ASK} color="#22d3ee" note="Failover: if a key is rate-limited or rejected the next key is used, and if a model errors the next model is tried, all before the first word is shown." /></CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><FileText className="size-4 text-accent" />The 10 steps explained</CardTitle></CardHeader>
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
