import { X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { getSettings, saveSettings, type Settings } from '@/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

export function SettingsDialog({ onClose }: { onClose: () => void }) {
  const [s, setS] = useState<Settings | null>(null)
  const [key, setKey] = useState('')
  const [model, setModel] = useState('')
  const [msg, setMsg] = useState('')

  useEffect(() => { getSettings().then((x) => { setS(x); setModel(x.model) }).catch((e) => setMsg(e.message)) }, [])

  async function save(clear = false) {
    try {
      const x = await saveSettings({ openrouter_key: clear ? '' : key || undefined, model })
      setS(x); setKey(''); setMsg(clear ? 'Token removed.' : 'Saved.')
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
          <Input value={model} onChange={(e) => setModel(e.target.value)} placeholder="meta-llama/llama-3.3-70b-instruct:free" />
        </label>
        {msg && <p role="status" className="text-sm text-muted-foreground">{msg}</p>}
        <div className="flex justify-between">
          <Button variant="outline" disabled={!s?.has_key} onClick={() => save(true)}>Remove token</Button>
          <Button onClick={() => save()}>Save</Button>
        </div>
      </div>
    </div>
  )
}
