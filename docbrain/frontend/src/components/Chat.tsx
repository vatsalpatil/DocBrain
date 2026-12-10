import { Send } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { ask } from '@/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { cn } from '@/lib/utils'

type Msg = { role: 'user' | 'ai'; text: string; sources?: string[]; model?: string | null }

export function Chat({ hasDocs }: { hasDocs: boolean }) {
  const [msgs, setMsgs] = useState<Msg[]>([])
  const [q, setQ] = useState('')
  const [busy, setBusy] = useState(false)
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => { end.current?.scrollIntoView?.({ behavior: 'smooth' }) }, [msgs])

  async function send(e: React.FormEvent) {
    e.preventDefault()
    const question = q.trim()
    if (!question || busy) return
    setQ(''); setBusy(true)
    setMsgs((m) => [...m, { role: 'user', text: question }])
    try {
      const r = await ask(question)
      setMsgs((m) => [...m, { role: 'ai', text: r.answer, model: r.model, sources: [...new Set(r.sources.map((s) => s.name))] }])
    } catch (err) {
      setMsgs((m) => [...m, { role: 'ai', text: `Error: ${(err as Error).message}` }])
    }
    setBusy(false)
  }

  return (
    <div className="flex h-full min-h-[28rem] flex-col rounded-lg border border-border bg-card">
      <div className="flex-1 space-y-3 overflow-auto p-4" aria-live="polite">
        {!msgs.length && <p className="text-sm text-muted-foreground">{hasDocs ? 'Ask anything about your uploaded files.' : 'Upload a file first, then ask questions about it.'}</p>}
        {msgs.map((m, i) => (
          <div key={i} className={cn('max-w-[85%] whitespace-pre-wrap rounded-lg px-3 py-2 text-sm', m.role === 'user' ? 'ml-auto bg-primary text-primary-foreground' : 'bg-muted')}>
            {m.text}
            {m.sources && m.sources.length > 0 && <p className="mt-2 text-xs text-muted-foreground">Sources: {m.sources.join(', ')}{m.model ? ` · ${m.model}` : ''}</p>}
          </div>
        ))}
        {busy && <p className="text-sm text-muted-foreground">Thinking…</p>}
        <div ref={end} />
      </div>
      <form onSubmit={send} className="flex gap-2 border-t border-border p-3">
        <Input aria-label="Question" placeholder="Ask about your data…" value={q} onChange={(e) => setQ(e.target.value)} />
        <Button type="submit" disabled={busy || !q.trim()}><Send className="size-4" />Send</Button>
      </form>
    </div>
  )
}
