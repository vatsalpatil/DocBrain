import { LayoutDashboard, MessageSquare, Settings } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { listDocs, upload, type Doc } from '@/api'
import { Chat } from '@/components/Chat'
import { Dashboard } from '@/components/Dashboard'
import { SettingsDialog } from '@/components/SettingsDialog'
import { Sidebar } from '@/components/Sidebar'
import { cn } from '@/lib/utils'

export default function App() {
  const [docs, setDocs] = useState<Doc[]>([])
  const [selected, setSelected] = useState<number | null>(null)
  const [showSettings, setShowSettings] = useState(false)
  const [tab, setTab] = useState<'dashboard' | 'chat'>('dashboard')
  const [dragging, setDragging] = useState(false)
  const [notes, setNotes] = useState<{ id: number; text: string; bad?: boolean }[]>([])
  const [pending, setPending] = useState<string | null>(null)

  const refresh = useCallback(() => listDocs().then((d) => { setDocs(d); setSelected((s) => (d.some((x) => x.id === s) ? s : d[0]?.id ?? null)) }), [])
  useEffect(() => { refresh() }, [refresh])

  async function addFiles(files: FileList | File[]) {
    for (const f of Array.from(files)) {
      const id = Date.now() + Math.random()
      try { await upload(f); setNotes((n) => [...n, { id, text: `Added ${f.name}` }]) }
      catch (e) { setNotes((n) => [...n, { id, text: `${f.name}: ${(e as Error).message.replace(`${f.name}: `, '')}`, bad: true }]) }
      setTimeout(() => setNotes((n) => n.filter((x) => x.id !== id)), 5000)
    }
    refresh()
  }

  const tabBtn = (id: 'dashboard' | 'chat', label: string, icon: React.ReactNode) => (
    <button onClick={() => setTab(id)} className={cn('flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm transition', tab === id ? 'bg-primary text-white' : 'text-muted-foreground hover:bg-muted hover:text-foreground')}>{icon}{label}</button>
  )

  return (
    <div className="flex h-screen">
      <Sidebar docs={docs} selected={selected} onSelect={setSelected} onChange={refresh} />
      <main className="relative flex min-w-0 flex-1 flex-col gap-4 overflow-hidden p-6"
        onDragOver={(e) => { if (e.dataTransfer.types.includes('Files')) { e.preventDefault(); setDragging(true) } }}
        onDragLeave={(e) => { if (e.currentTarget === e.target) setDragging(false) }}
        onDrop={(e) => { e.preventDefault(); setDragging(false); addFiles(e.dataTransfer.files) }}>
        {dragging && <div className="pointer-events-none absolute inset-3 z-20 grid place-items-center rounded-2xl border-2 border-dashed border-primary bg-primary/10 text-lg font-medium backdrop-blur-sm">Drop files to add them to DocBrain</div>}
        <div className="absolute bottom-4 right-4 z-20 space-y-2" aria-live="polite">
          {notes.map((n) => <p key={n.id} className={cn('glass rounded-lg border px-3 py-2 text-sm', n.bad ? 'border-red-500/50 text-red-300' : 'border-border')}>{n.text}</p>)}
        </div>
        <div className="flex items-center gap-1">
          {tabBtn('dashboard', 'Dashboard', <LayoutDashboard className="size-4" />)}
          {tabBtn('chat', 'Chat', <MessageSquare className="size-4" />)}
          <button onClick={() => setShowSettings(true)} className="ml-auto flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm text-muted-foreground hover:bg-muted hover:text-foreground"><Settings className="size-4" />Settings</button>
        </div>
        <div className="min-h-0 flex-1 overflow-auto">
          {tab === 'dashboard'
            ? <Dashboard docs={docs} selected={selected} onAsk={(q) => { setPending(q); setTab('chat') }} />
            : <Chat hasDocs={docs.length > 0} pending={pending} onPendingUsed={() => setPending(null)} onFiles={addFiles} />}
        </div>
      </main>
      {showSettings && <SettingsDialog onClose={() => setShowSettings(false)} />}
    </div>
  )
}
