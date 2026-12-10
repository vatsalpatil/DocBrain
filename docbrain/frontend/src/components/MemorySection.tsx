import { Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { deleteMemory, getMemory, saveSettings, type MemoryNote, type Settings } from '@/api'
import { Button } from '@/components/ui/button'
import { confirmAction } from '@/lib/confirm'

/** DocBrain's own notes, learned from answers it gave. Used (with a "may be outdated" label) when a new chat asks something related. */
export function MemorySection({ settings, onSettings }: { settings: Settings | null; onSettings: (s: Settings) => void }) {
  const [notes, setNotes] = useState<MemoryNote[]>([])
  const [err, setErr] = useState('')
  const load = () => getMemory().then(setNotes).catch((e) => setErr((e as Error).message))
  useEffect(() => { void load() }, [])
  const on = settings?.memory ?? true
  return (
    <div className="space-y-4">
      <label className="flex items-start gap-3 text-sm">
        <input type="checkbox" className="mt-1 size-4 accent-[var(--color-primary)]" checked={on} onChange={async (e) => onSettings(await saveSettings({ memory: e.target.checked }))} />
        <span><b>Learn from my chats</b><br /><span className="text-muted-foreground">After a grounded answer, DocBrain keeps a short note (question, answer and sources). New chats on related topics can use these notes. Notes stay on this server and are never used when you limit a chat to chosen files.</span></span>
      </label>
      {err && <p role="alert" className="text-sm text-red-400">{err}</p>}
      <div className="flex items-center justify-between text-sm text-muted-foreground">
        <span>{notes.length} note{notes.length === 1 ? '' : 's'}</span>
        {!!notes.length && <Button variant="outline" size="sm" onClick={async () => { if (await confirmAction({ title: 'Delete every memory note?', message: 'DocBrain forgets everything it learned from earlier answers. This cannot be undone.', confirmLabel: 'Delete all' })) { await deleteMemory(); void load() } }}>Clear all</Button>}
      </div>
      <ul className="space-y-2">
        {notes.map((n) => (
          <li key={n.id} className="rounded-xl border border-border bg-card/60 p-3 text-sm">
            <div className="flex items-start justify-between gap-2">
              <p className="font-medium">{n.topic}</p>
              <button type="button" aria-label="Delete note" onClick={async () => { if (await confirmAction({ title: 'Delete this note?', message: n.topic })) { await deleteMemory(n.id); void load() } }} className="rounded p-1 text-muted-foreground hover:bg-muted hover:text-foreground"><Trash2 className="size-4" /></button>
            </div>
            <p className="mt-1 line-clamp-3 text-muted-foreground">{n.fact}</p>
            <p className="mt-1 text-xs text-muted-foreground">{new Date(n.created * 1000).toLocaleDateString()} · from {n.origin} · {n.sources.join(', ')} · used {n.used}×</p>
          </li>
        ))}
        {!notes.length && <li className="rounded-xl border border-dashed border-border p-4 text-center text-sm text-muted-foreground">No notes yet. They appear after DocBrain answers from your files or the web.</li>}
      </ul>
    </div>
  )
}
