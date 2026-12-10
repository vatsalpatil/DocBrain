import { useCallback, useEffect, useState } from 'react'
import { listDocs, type Doc } from '@/api'
import { Chat } from '@/components/Chat'
import { Dashboard } from '@/components/Dashboard'
import { Sidebar } from '@/components/Sidebar'
import { SettingsDialog } from '@/components/SettingsDialog'
import { Settings } from 'lucide-react'
import { Button } from '@/components/ui/button'

export default function App() {
  const [docs, setDocs] = useState<Doc[]>([])
  const [selected, setSelected] = useState<number | null>(null)
  const [showSettings, setShowSettings] = useState(false)
  const [tab, setTab] = useState<'dashboard' | 'chat'>('dashboard')

  const refresh = useCallback(() => listDocs().then((d) => { setDocs(d); setSelected((s) => (d.some((x) => x.id === s) ? s : d[0]?.id ?? null)) }), [])
  useEffect(() => { refresh() }, [refresh])

  return (
    <div className="flex h-screen">
      <Sidebar docs={docs} selected={selected} onSelect={setSelected} onChange={refresh} />
      <main className="flex min-w-0 flex-1 flex-col gap-4 overflow-auto p-6">
        <div className="flex gap-2">
          <Button variant={tab === 'dashboard' ? 'default' : 'outline'} onClick={() => setTab('dashboard')}>Dashboard</Button>
          <Button variant={tab === 'chat' ? 'default' : 'outline'} onClick={() => setTab('chat')}>Chat</Button>
          <Button variant="outline" className="ml-auto" onClick={() => setShowSettings(true)}><Settings className="size-4" />Settings</Button>
        </div>
        {tab === 'dashboard' ? <Dashboard docs={docs} selected={selected} /> : <Chat hasDocs={docs.length > 0} />}
      </main>
      {showSettings && <SettingsDialog onClose={() => setShowSettings(false)} />}
    </div>
  )
}
