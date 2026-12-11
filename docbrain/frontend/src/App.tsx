import { AudioLines, Database, Loader2, Menu, MessageSquare, PanelLeftClose, PanelLeftOpen, Workflow } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Ambient } from '@/components/Ambient'
import { ConfirmHost } from '@/components/ConfirmHost'
import { UsageBadge } from '@/components/UsageBadge'
import { VoiceLab } from '@/components/VoiceLab'
import { createFolder, listDocs, listFolders, upload, type Doc, type Folder, type Scope } from '@/api'
import { Chat } from '@/components/Chat'
import { ChatHistory } from '@/components/ChatHistory'
import { CHAT_FOLDER, DataSources } from '@/components/DataSources'
import { SettingsPage } from '@/components/SettingsPage'
import { HowItWorks } from '@/components/HowItWorks'
import { Viewer } from '@/components/Viewer'
import { cn } from '@/lib/utils'
import { useUsage } from '@/lib/useUsage'
import { useChats } from '@/lib/chats'

type Tab = 'chat' | 'data' | 'voice' | 'flow' | 'settings'

export default function App() {
  const [docs, setDocs] = useState<Doc[]>([])
  const [folders, setFolders] = useState<Folder[]>([])
  const [folder, setFolder] = useState<number | null>(null)
  const [recent, setRecent] = useState<number[]>([]) // files attached in chat most recently, for "move these to ..."
  const [scope, setScope] = useState<Scope>({ folders: [], docs: [] }) // chat scope is separate from the Data sources browsing folder; default is all documents
  const [selected, setSelected] = useState<number | null>(null)
  const [tab, setTab] = useState<Tab>('chat')
  const [dragging, setDragging] = useState(false)
  const [ups, setUps] = useState<{ id: number; name: string; phase: 'sending' | 'processing'; frac: number; since: number; media: boolean }[]>([]) // uploads in progress
  const [tickNow, setTickNow] = useState(Date.now())
  useEffect(() => { if (!ups.length) return; const t = window.setInterval(() => setTickNow(Date.now()), 500); return () => window.clearInterval(t) }, [ups.length])
  const [notes, setNotes] = useState<{ id: number; text: string; bad?: boolean }[]>([])
  const [menu, setMenu] = useState(false)
  const [sw, setSw] = useState(() => Math.min(520, Math.max(200, Number(localStorage.getItem('sidebarW')) || 288)))
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('sidebarCollapsed') === '1')
  useEffect(() => { localStorage.setItem('sidebarW', String(sw)) }, [sw])
  useEffect(() => { localStorage.setItem('sidebarCollapsed', collapsed ? '1' : '0') }, [collapsed])
  const clampW = (n: number) => Math.min(520, Math.max(200, n))
  const startDrag = (e: React.PointerEvent<HTMLDivElement>) => {
    e.preventDefault()
    const x0 = e.clientX, w0 = sw
    const move = (m: PointerEvent) => setSw(clampW(w0 + m.clientX - x0))
    const up = () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); document.body.style.cursor = ''; document.body.style.userSelect = '' }
    document.body.style.cursor = 'col-resize'; document.body.style.userSelect = 'none'
    window.addEventListener('pointermove', move); window.addEventListener('pointerup', up)
  }
  const [viewing, setViewing] = useState<number | null>(null)
  const [pending, setPending] = useState<string | null>(null)
  const hist = useChats()
  const ask = (q: string) => { hist.newChat(); setPending(q); setTab('chat') }

  const usage = useUsage(5000)
  const live = usage?.keys.filter((k) => k.enabled && !k.exhausted).length ?? 0

  const refresh = useCallback(() => Promise.all([listDocs(), listFolders()]).then(([d, f]) => {
    setDocs(d); setFolders(f)
    setSelected((s) => (d.some((x) => x.id === s) ? s : d[0]?.id ?? null))
    setFolder((cur) => (cur != null && !f.some((x) => x.id === cur) ? null : cur))
  }), [])
  useEffect(() => { refresh() }, [refresh])
  useEffect(() => { window.addEventListener('docs-changed', refresh); return () => window.removeEventListener('docs-changed', refresh) }, [refresh])

  /** Imports files. Files attached in the chat go to the "Chat uploads" folder so they show up in Data sources too. */
  async function addFiles(files: FileList | File[], from: 'chat' | 'import' = 'import'): Promise<number[]> {
    const ids: number[] = [] // document id per file, in order (-1 = failed)
    const list = Array.from(files) // copy now: the input's FileList is live and is emptied when the input resets
    let target = folder
    if (from === 'chat') {
      try {
        const fs = await listFolders()
        target = fs.find((f) => f.name === CHAT_FOLDER && f.parent_id == null)?.id ?? ((await createFolder(CHAT_FOLDER, null)) as Folder).id
      } catch { target = folder }
    }
    if (from === 'chat') setRecent([])
    for (const f of list) {
      const id = Date.now() + Math.random()
      const media = /\.(mp3|wav|m4a|ogg|webm|flac|aac|mp4|mov|mkv|avi)$/i.test(f.name)
      setUps((u) => [...u, { id, name: f.name, phase: 'sending', frac: 0, since: Date.now(), media }])
      try { const r = (await upload(f, target, (phase, frac) => setUps((u) => u.map((x) => (x.id === id ? { ...x, phase, frac } : x))))) as { id: number }; ids.push(r.id); if (from === 'chat') setRecent((x) => [...x, r.id]); setNotes((n) => [...n, { id, text: from === 'chat' ? `Added ${f.name} to ${CHAT_FOLDER}` : `Added ${f.name}` }]) }
      catch (e) { ids.push(-1); setNotes((n) => [...n, { id, text: `${f.name}: ${(e as Error).message.replace(`${f.name}: `, '')}`, bad: true }]) }
      setUps((u) => u.filter((x) => x.id !== id))
      setTimeout(() => setNotes((n) => n.filter((x) => x.id !== id)), 5000)
    }
    refresh()
    return ids
  }

  const tabBtn = (id: Tab, label: string, icon: React.ReactNode) => (
    <button onClick={() => setTab(id)} className={cn('flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm transition', tab === id ? 'bg-primary text-white' : 'text-muted-foreground hover:bg-muted hover:text-foreground')}>{icon}{label}</button>
  )

  return (
    <div className="flex h-screen">
      <Ambient />
      <ConfirmHost />
      {menu && <div className="fixed inset-0 z-20 bg-black/50 md:hidden" onClick={() => setMenu(false)} />}
      <div style={{ ['--sw' as string]: `${collapsed ? 0 : sw}px` }}
        className={cn('fixed inset-y-0 left-0 z-30 w-72 max-w-[85vw] transition-transform md:relative md:w-[var(--sw)] md:max-w-none md:translate-x-0 md:shrink-0', menu ? 'translate-x-0' : '-translate-x-full', collapsed && 'md:overflow-hidden')}>
        <ChatHistory chats={hist.chats} activeId={hist.activeId} showActive={tab === 'chat'} onSelect={(id) => { hist.setActiveId(id); setTab('chat'); setMenu(false) }}
          onNew={() => { hist.newChat(); setTab('chat'); setMenu(false) }} onDelete={hist.remove} onRename={hist.rename} onClearAll={hist.clearAll} settingsActive={tab === 'settings'} onSettings={() => { setTab('settings'); setMenu(false) }} />
        {!collapsed && (
          <div role="separator" aria-orientation="vertical" aria-label="Resize sidebar (double-click to reset)" tabIndex={0} onPointerDown={startDrag}
            onDoubleClick={() => setSw(288)} onKeyDown={(e) => { if (e.key === 'ArrowLeft') setSw((w) => clampW(w - 16)); if (e.key === 'ArrowRight') setSw((w) => clampW(w + 16)) }}
            className="absolute inset-y-0 -right-1 z-10 hidden w-2 cursor-col-resize hover:bg-primary/40 focus:bg-primary/60 focus:outline-none md:block" />
        )}
      </div>
      <main className="relative flex min-w-0 flex-1 flex-col gap-4 overflow-hidden p-3 sm:p-6"
        onDragOver={(e) => { if (e.dataTransfer.types.includes('Files')) { e.preventDefault(); setDragging(true) } }}
        onDragLeave={(e) => { if (e.currentTarget === e.target) setDragging(false) }}
        onDrop={(e) => { e.preventDefault(); setDragging(false); const fl = Array.from(e.dataTransfer.files); if (tab === 'chat') window.dispatchEvent(new CustomEvent('chat-attach', { detail: fl })); else void addFiles(fl) }}>
        {dragging && <div className="pointer-events-none absolute inset-3 z-20 grid place-items-center rounded-2xl border-2 border-dashed border-primary bg-primary/10 text-lg font-medium backdrop-blur-sm">Drop files to add them to DocBrain</div>}
        <div className="absolute bottom-4 right-4 z-20 space-y-2" aria-live="polite">
          {ups.map((u) => {
            const secs = Math.round((tickNow - u.since) / 1000), sending = u.phase === 'sending'
            return (
              <div key={u.id} role="status" className="glass w-80 rounded-lg border border-border px-3 py-2.5 text-sm">
                <div className="flex items-center gap-2"><Loader2 className="size-4 shrink-0 animate-spin text-accent" /><span className="min-w-0 flex-1 truncate font-medium">{u.name}</span><span className="tabular-nums text-xs text-muted-foreground">{sending ? `${Math.round(u.frac * 100)}%` : `${secs}s`}</span></div>
                <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-muted"><div className={cn('h-full rounded-full bg-gradient-to-r from-primary to-accent', !sending && 'animate-pulse')} style={{ width: `${sending ? Math.max(3, u.frac * 100) : 100}%` }} /></div>
                <p className="mt-1.5 text-xs text-muted-foreground">{sending ? 'Uploading…' : u.media ? 'Uploaded. Transcribing the speech, this can take a minute or more. If another recording is being analysed, it waits its turn.' : 'Uploaded. Reading the file…'}</p>
              </div>
            )
          })}
          {notes.map((n) => <p key={n.id} className={cn('glass rounded-lg border px-3 py-2 text-sm', n.bad ? 'border-red-500/50 text-red-300' : 'border-border')}>{n.text}</p>)}
        </div>
        <div className="flex flex-wrap items-center gap-1">
          <button aria-label={collapsed ? 'Show sidebar' : 'Hide sidebar'} title={collapsed ? 'Show sidebar' : 'Hide sidebar'} onClick={() => setCollapsed((c) => !c)} className="hidden size-8 place-items-center rounded-md hover:bg-muted md:grid">{collapsed ? <PanelLeftOpen className="size-5" /> : <PanelLeftClose className="size-5" />}</button>
          <button aria-label="Open chat history" onClick={() => setMenu(true)} className="grid size-8 place-items-center rounded-md hover:bg-muted md:hidden"><Menu className="size-5" /></button>
          {tabBtn('chat', 'Chat', <MessageSquare className="size-4" />)}
          {tabBtn('data', 'Data sources', <Database className="size-4" />)}
          {tabBtn('voice', 'Voice Lab', <AudioLines className="size-4" />)}
          {tabBtn('flow', 'How it works', <Workflow className="size-4" />)}
          <span className="flex-1" />
          {usage && usage.keys.length > 0 && (
            <UsageBadge usage={usage} live={live} onSettings={() => { sessionStorage.setItem('settingsSection', 'usage'); setTab('settings') }} />
          )}
        </div>
        <div className={cn('-mx-3 -mb-3 min-h-0 flex-1 sm:-mx-6 sm:-mb-6', tab === 'chat' ? 'overflow-hidden' : 'overflow-auto px-3 pb-3 sm:px-6 sm:pb-6')}>
          {tab === 'settings' ? <SettingsPage />
            : tab === 'flow' ? <HowItWorks onGo={setTab} />
            : tab === 'voice' ? <VoiceLab docs={docs} onSaved={refresh} onAskDoc={(id, q) => { setScope({ folders: [], docs: [id] }); ask(q) }} />
            : tab === 'data' ? <DataSources docs={docs} folders={folders} folder={folder} selected={selected} onFolder={setFolder} onSelect={setSelected} onView={setViewing} onChange={refresh} onFiles={(f) => addFiles(f)} onAsk={ask} />
            : <Chat key={hist.activeId} initial={hist.chats.find((c) => c.id === hist.activeId)?.msgs ?? []} onSave={(m) => hist.save(hist.activeId, m)} hasDocs={docs.length > 0} recent={recent} docs={docs} folders={folders} scope={{ folders: scope.folders.filter((id) => folders.some((f) => f.id === id)), docs: scope.docs.filter((id) => docs.some((d) => d.id === id)) }} onScope={setScope} pending={pending} onPendingUsed={() => setPending(null)} onFiles={(f) => addFiles(f, 'chat')} />}
        </div>
      </main>
      {viewing != null && <Viewer id={viewing} onClose={() => setViewing(null)} onAsk={ask} />}
    </div>
  )
}
