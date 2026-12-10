import { X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { getSettings, listModels, saveSettings, type ModelInfo, type Settings } from '@/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

export function SettingsDialog({ onClose }: { onClose: () => void }) {
  const [s, setS] = useState<Settings | null>(null)
  const [key, setKey] = useState('')
  const [model, setModel] = useState('')
  const [msg, setMsg] = useState('')
  const [filter, setFilter] = useState('')
  const [models, setModels] = useState<ModelInfo[]>([])
  const [loadingModels, setLoadingModels] = useState(false)

  async function loadModels() {
    setLoadingModels(true)
    try { setModels(await listModels()) } catch (e) { setMsg((e as Error).message) }
    setLoadingModels(false)
  }

  useEffect(() => { getSettings().then((x) => { setS(x); setModel(x.model); if (x.has_key) loadModels() }).catch((e) => setMsg(e.message)) }, [])

  async function save(clear = false) {
    try {
      const x = await saveSettings({ openrouter_key: clear ? '' : key || undefined, model })
      setS(x); setKey(''); setMsg(clear ? 'Token removed.' : 'Saved.')
      if (clear) setModels([]); else if (x.has_key) loadModels()
    } catch (e) { setMsg((e as Error).message) }
  }

  return (
    <div className="fixed inset-0 z-10 flex items-center justify-center bg-black/40 p-4" role="dialog" aria-modal="true" aria-label="Settings">
      <div className="w-full max-w-md space-y-4 rounded-lg bg-card p-5 shadow-lg">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold">Settings</h2>
          <Button variant="ghost" size="icon" aria-label="Close" onClick={onClose}><X className="size-4" /></Button>
        </div>
        <label className="block space-y-1 text-sm">
          <span className="font-medium">OpenRouter API token</span>
          <Input type="password" autoComplete="off" placeholder={s?.has_key ? `Saved (${s.key_hint}) - enter a new one to replace` : 'sk-or-...'} value={key} onChange={(e) => setKey(e.target.value)} />
          <span className="text-xs text-muted-foreground">Stored only on this computer (backend/settings.json). Get one at openrouter.ai/keys.</span>
        </label>
        <label className="block space-y-1 text-sm">
          <span className="font-medium">Model</span>
          <Input value={model} onChange={(e) => { setModel(e.target.value); setFilter(e.target.value) }} placeholder="openrouter/free" />
        </label>
        {loadingModels && <p className="text-sm text-muted-foreground">Loading model suggestions…</p>}
        {models.length > 0 && (
          <div className="space-y-1">
            <p className="text-xs font-medium text-muted-foreground">Suggested models (free first) - click to use</p>
            <ul className="max-h-44 overflow-auto rounded-md border border-border text-sm">
              {models.filter((m) => !filter || m.id.toLowerCase().includes(filter.toLowerCase()) || m.name.toLowerCase().includes(filter.toLowerCase())).slice(0, 30).map((m) => (
                <li key={m.id}>
                  <button type="button" onClick={() => setModel(m.id)} className="flex w-full items-center justify-between gap-2 px-2 py-1.5 text-left hover:bg-muted">
                    <span className="truncate">{m.name}<span className="block truncate text-xs text-muted-foreground">{m.id}</span></span>
                    {m.free && <span className="shrink-0 rounded-full bg-green-500/15 px-2 text-xs text-green-400">free</span>}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
        {msg && <p role="status" className="text-sm text-muted-foreground">{msg}</p>}
        <div className="flex justify-between">
          <Button variant="outline" disabled={!s?.has_key} onClick={() => save(true)}>Remove token</Button>
          <Button onClick={() => save()}>Save</Button>
        </div>
      </div>
    </div>
  )
}
