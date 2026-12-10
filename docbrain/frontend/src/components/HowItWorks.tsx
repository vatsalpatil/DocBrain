import { Workflow } from 'lucide-react'
import { Rich } from '@/components/Rich'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { DIAGRAMS, STEPS } from '@/lib/flow'

export function HowItWorks({ onGo }: { onGo: (tab: 'dashboard' | 'chat') => void }) {
  return (
    <div className="space-y-5 pb-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold"><Workflow className="size-6 text-accent" /><span className="gradient-text">How DocBrain works</span></h1>
        <p className="text-sm text-muted-foreground">The architecture, the flow of data, and what each step does. Everything runs on your computer; only the matching text snippets go to the AI.</p>
      </div>

      <ol className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3" aria-label="Steps">
        {STEPS.map((s) => (
          <li key={s.n} className="glass flex gap-3 rounded-xl border border-border p-3">
            <span className="grid size-8 shrink-0 place-items-center rounded-full bg-primary text-sm font-bold text-primary-foreground">{s.n}</span>
            <div className="min-w-0 space-y-1">
              <h2 className="font-semibold">{s.title}</h2>
              <p className="text-sm text-muted-foreground">{s.text}</p>
              <p className="truncate text-xs text-accent">{s.where}</p>
            </div>
          </li>
        ))}
      </ol>

      {DIAGRAMS.map((d) => (
        <Card key={d.id} className="glass">
          <CardHeader><CardTitle>{d.title}</CardTitle></CardHeader>
          <CardContent className="overflow-auto"><div className="md min-w-0"><Rich>{'```mermaid\n' + d.code + '\n```'}</Rich></div></CardContent>
        </Card>
      ))}

      <div className="flex flex-wrap gap-2">
        <button onClick={() => onGo('dashboard')} className="rounded-lg bg-primary px-4 py-2 text-sm text-primary-foreground">Go to Dashboard</button>
        <button onClick={() => onGo('chat')} className="rounded-lg border border-border px-4 py-2 text-sm hover:bg-muted">Try the chat</button>
      </div>
    </div>
  )
}
