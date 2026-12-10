import { Trash2, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { addKey, getSettings, listModels, patchKey, removeKey, saveSettings, type ModelInfo, type Settings } from '@/api'
import { AppearanceSection } from '@/components/AppearanceSection'
import { UsagePanel } from '@/components/UsagePanel'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

export function SettingsDialog({ onClose }: { onClose: () => void }) {
  const [s, setS] = useState<Settings | null>(null)
  const [key, setKey] = useState('')
  const [label, setLabel] = useState('')
  const [model, setModel] = useState('')
  const [filter, setFilter] = useState('')
  const [msg, setMsg] = useState('')
  const [models, setModels] = useState<ModelInfo[]>([])
  const [loadingModels, setLoadingModels] = useState(false)

  async function loadModels() {
    setLoadingModels(true)
    try { setModels(await listModels()) } catch (e) { setMsg((e as Error).message) }
    setLoadingModels(false)
  }
  const apply = (x: Settings) => { setS(x); if (x.has_key && !models.length) loadModels() }
  const guard = async (f: () => Promise<Settings>, ok = '') => { try { apply(await f()); setMsg(ok) } catch (e) { setMsg((e as Error).message) } }

  useEffect(() => { getSettings().then((x) => { setModel(x.model); apply(x) }).catch((e) => setMsg(e.message)) }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const shown = models.filter((m) => !filter || m.id.toLowerCase().includes(filter.toLowerCase()) || m.name.toLowerCase().includes(filter.toLowerCase())).slice(0, 30)

  return (
    <div className="fixed inset-0 z-30 flex items-center justify-center bg-black/60 p-4" role="dialog" aria-modal="true" aria-label="Settings">
      <div className="glass max-h-[92vh] w-full max-w-2xl space-y-5 overflow-auto rounded-2xl border border-border p-5 shadow-2xl">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Settings</h2>
          <Button variant="ghost" size="icon" aria-label="Close" onClick={onClose}><X className="size-4" /></Button>
        </div>

        <section className="space-y-2">
          <h3 className="text-sm font-semibold">OpenRouter API keys</h3>
          <p className="text-xs text-muted-foreground">Add several keys. When one hits its limit (or is rejected) DocBrain automatically switches to the next enabled key. Keys stay on this computer (backend/settings.json).</p>
          <ul className="space-y-1">
            {s?.keys.map((k, i) => (
              <li key={k.id} className="flex items-center gap-2 rounded-lg border border-border bg-muted/50 px-3 py-2 text-sm">
                <span className="w-5 text-xs text-muted-foreground">{i + 1}</span>
                <span className="min-w-0 flex-1 truncate">{k.label} <span className="text-xs text-muted-foreground">{k.hint}</span></span>
                {k.exhausted && <span className="rounded-full bg-amber-500/15 px-2 text-xs text-amber-300">resting</span>}
                <label className="flex items-center gap-1.5 text-xs"><input type="checkbox" checked={k.enabled} onChange={(e) => guard(() => patchKey(k.id, { enabled: e.target.checked }))} />Enabled</label>
                <button aria-label={`Remove ${k.label}`} onClick={() => guard(() => removeKey(k.id), 'Key removed.')} className="text-muted-foreground hover:text-red-400"><Trash2 className="size-4" /></button>
              </li>
            ))}
            {s && !s.keys.length && <li className="text-sm text-muted-foreground">No keys yet - add your first one below.</li>}
          </ul>
          <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (key.trim()) guard(() => addKey(key, label), 'Key added.').then(() => { setKey(''); setLabel('') }) }}>
            <Input aria-label="Key label" className="w-32" placeholder="Label" value={label} onChange={(e) => setLabel(e.target.value)} />
            <Input aria-label="API token" type="password" autoComplete="off" placeholder="sk-or-..." value={key} onChange={(e) => setKey(e.target.value)} />
            <Button type="submit" disabled={!key.trim()}>Add key</Button>
          </form>
        </section>

        <AppearanceSection />

        <section className="space-y-2">
          <h3 className="text-sm font-semibold">Live token stats</h3>
          <UsagePanel />
        </section>

        <section className="space-y-2">
          <h3 className="text-sm font-semibold">Model</h3>
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-1" checked={s?.model_mode !== 'manual'} onChange={(e) => guard(() => saveSettings({ model_mode: e.target.checked ? 'auto' : 'manual' }))} />
            <span><b>Auto-select the best model for each question</b><span className="block text-xs text-muted-foreground">Picks a model that can read your content (images need a vision model, long files need a big context window) and that suits the task (analysis and charts get a stronger model, quick lookups a faster one). If a model is rate-limited or unavailable it falls through to the next best.</span></span>
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" disabled={s?.model_mode === 'manual'} checked={s?.prefer_free ?? true} onChange={(e) => guard(() => saveSettings({ prefer_free: e.target.checked }))} />Prefer free models
          </label>
          <p className="text-xs text-muted-foreground">{s?.model_mode === 'manual' ? 'Auto is off: this model is always used.' : 'Auto is on: the model below is only used if you turn Auto off.'}</p>
          <div className="flex gap-2">
            <Input aria-label="Model" value={model} onChange={(e) => { setModel(e.target.value); setFilter(e.target.value) }} placeholder="openrouter/free" />
            <Button onClick={() => guard(() => saveSettings({ model }), 'Model saved.')}>Save</Button>
          </div>
          {loadingModels && <p className="text-sm text-muted-foreground">Loading model suggestions…</p>}
          {shown.length > 0 && (
            <ul className="max-h-44 overflow-auto rounded-lg border border-border text-sm" aria-label="Suggested models">
              {shown.map((m) => (
                <li key={m.id}>
                  <button type="button" onClick={() => { setModel(m.id); guard(() => saveSettings({ model: m.id }), `Saved ${m.name}.`) }} className="flex w-full items-center justify-between gap-2 px-3 py-1.5 text-left hover:bg-muted">
                    <span className="truncate">{m.name}<span className="block truncate text-xs text-muted-foreground">{m.id}</span></span>
                    <span className="flex shrink-0 gap-1">
                      {m.input?.includes('image') && <span className="rounded-full bg-sky-500/15 px-2 text-xs text-sky-300">vision</span>}
                      {m.free && <span className="rounded-full bg-green-500/15 px-2 text-xs text-green-400">free</span>}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
        {msg && <p role="status" className="text-sm text-muted-foreground">{msg}</p>}
      </div>
    </div>
  )
}
