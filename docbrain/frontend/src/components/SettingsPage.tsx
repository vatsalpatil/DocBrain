import { Activity as ActivityIcon, Brain, UserRound, Check, Copy, Cpu, Eye, EyeOff, Gauge, KeyRound, Palette, Plug, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { addKey, getSettings, listModels, patchKey, removeKey, revealKey, saveSettings, type ModelInfo, type Settings } from '@/api'
import { AccountSection } from '@/components/AccountSection'
import { ActivitySection } from '@/components/ActivitySection'
import { AppearanceSection } from '@/components/AppearanceSection'
import { McpSection } from '@/components/McpSection'
import { MemorySection } from '@/components/MemorySection'
import { UsagePanel } from '@/components/UsagePanel'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { Input } from '@/components/ui/input'
import { confirmAction } from '@/lib/confirm'

/** One stored key. Masked by default; Show fetches the full key from the local backend and hides it again after 30 s. */
function KeyReveal({ id, hint }: { id: string; hint: string }) {
  const [full, setFull] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)
  const [err, setErr] = useState('')
  useEffect(() => { if (full == null) return; const t = window.setTimeout(() => setFull(null), 30000); return () => window.clearTimeout(t) }, [full])
  async function toggle() { if (full != null) return setFull(null); try { setErr(''); setFull((await revealKey(id)).key) } catch (e) { setErr((e as Error).message) } }
  return (
    <span className="flex min-w-0 items-center gap-1.5">
      <code className={full != null ? 'min-w-0 select-all break-all rounded bg-background/70 px-1.5 py-0.5 text-xs' : 'text-xs text-muted-foreground'}>{full ?? hint}</code>
      <button type="button" onClick={toggle} aria-pressed={full != null} aria-label={full != null ? 'Hide key' : 'Show key'} title={full != null ? 'Hide key' : 'Show key'} className="shrink-0 text-muted-foreground hover:text-foreground">{full != null ? <EyeOff className="size-4" /> : <Eye className="size-4" />}</button>
      {full != null && <button type="button" aria-label="Copy key" title="Copy key" onClick={() => { navigator.clipboard?.writeText(full); setCopied(true); window.setTimeout(() => setCopied(false), 1500) }} className="shrink-0 text-muted-foreground hover:text-foreground">{copied ? <Check className="size-4 text-green-400" /> : <Copy className="size-4" />}</button>}
      {err && <span role="alert" className="text-xs text-red-400">{err}</span>}
    </span>
  )
}

type Sec = 'keys' | 'appearance' | 'usage' | 'model' | 'memory' | 'mcp' | 'activity' | 'account'
const SECTIONS: { id: Sec; label: string; hint: string; icon: typeof KeyRound }[] = [
  { id: 'keys', label: 'API keys', hint: 'OpenRouter tokens and failover', icon: KeyRound },
  { id: 'appearance', label: 'Appearance', hint: 'Themes, fonts, text size', icon: Palette },
  { id: 'usage', label: 'Usage', hint: 'Used vs remaining tokens', icon: Gauge },
  { id: 'model', label: 'Models', hint: 'Auto routing and model choice', icon: Cpu },
  { id: 'memory', label: 'Memory', hint: 'What DocBrain has learned', icon: Brain },
  { id: 'mcp', label: 'MCP', hint: 'Connect other AI apps', icon: Plug },
  { id: 'activity', label: 'Data & activity', hint: 'Storage, usage tracking', icon: ActivityIcon },
  { id: 'account', label: 'Account', hint: 'Who is signed in, sign out', icon: UserRound },
]

export function SettingsPage() {
  const [sec, setSec] = useState<Sec>(() => (sessionStorage.getItem('settingsSection') as Sec) || 'keys')
  useEffect(() => { sessionStorage.setItem('settingsSection', sec) }, [sec])
  const [s, setS] = useState<Settings | null>(null)
  const [hasAuth, setHasAuth] = useState(false) // the Account page only exists when this server has a sign-in
  useEffect(() => { fetch('/api/whoami').then((r) => (r.ok ? r.json() : null)).then((w) => setHasAuth(!!w?.auth)).catch(() => {}) }, [])
  const [key, setKey] = useState('')
  const [label, setLabel] = useState('')
  const [showNew, setShowNew] = useState(false)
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
    <div className="mx-auto grid w-full max-w-6xl gap-6 pb-8 xl:grid-cols-[14rem_1fr]">
      <nav aria-label="Settings sections" className="xl:sticky xl:top-0 xl:self-start">
        <h1 className="mb-3 text-2xl font-bold"><span className="gradient-text">Settings</span></h1>
        <ul className="flex gap-2 overflow-x-auto xl:flex-col xl:gap-1">
          {SECTIONS.filter((x) => x.id !== 'account' || hasAuth).map((x) => (
            <li key={x.id} className="shrink-0">
              <button type="button" onClick={() => setSec(x.id)} aria-current={sec === x.id ? 'page' : undefined}
                className={cn('flex w-full items-center gap-3 rounded-xl px-3 py-2 text-left transition', sec === x.id ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-muted hover:text-foreground')}>
                <x.icon className="size-4 shrink-0" />
                <span className="min-w-0"><span className="block text-sm font-medium">{x.label}</span><span className="hidden truncate text-xs opacity-80 xl:block">{x.hint}</span></span>
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <div className="min-w-0 space-y-4">
        {sec === 'keys' && (
          <div className="glass space-y-4 rounded-2xl border border-border p-5">
            <div><h2 className="text-lg font-semibold">API keys</h2><p className="text-sm text-muted-foreground">Add several OpenRouter keys. When one hits its limit or is rejected, DocBrain switches to the next enabled key automatically. Keys stay on this computer (backend/settings.json).</p></div>
        <section className="space-y-2">
          <p className="text-xs text-muted-foreground">Add several keys. When one hits its limit (or is rejected) DocBrain automatically switches to the next enabled key. Keys stay on this computer (backend/settings.json).</p>
          <ul className="space-y-1">
            {s?.keys.map((k, i) => (
              <li key={k.id} className="flex items-center gap-2 rounded-lg border border-border bg-muted/50 px-3 py-2 text-sm">
                <span className="w-5 text-xs text-muted-foreground">{i + 1}</span>
                <span className="min-w-0 flex-1"><span className="block truncate">{k.label}</span><KeyReveal id={k.id} hint={k.hint} /></span>
                {k.exhausted && <span className="rounded-full bg-amber-500/15 px-2 text-xs text-amber-300">resting</span>}
                <label className="flex items-center gap-1.5 text-xs"><input type="checkbox" checked={k.enabled} onChange={(e) => guard(() => patchKey(k.id, { enabled: e.target.checked }))} />Enabled</label>
                <button aria-label={`Remove ${k.label}`} onClick={async () => { if (await confirmAction({ title: `Remove "${k.label}"?`, message: 'The key is deleted from this server. Make sure you still have a copy if you need it again.', confirmLabel: 'Remove' })) guard(() => removeKey(k.id), 'Key removed.') }} className="text-muted-foreground hover:text-red-400"><Trash2 className="size-4" /></button>
              </li>
            ))}
            {s && !s.keys.length && <li className="text-sm text-muted-foreground">No keys yet - add your first one below.</li>}
          </ul>
          <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (key.trim()) guard(() => addKey(key, label), 'Key added.').then(() => { setKey(''); setLabel('') }) }}>
            <Input aria-label="Key label" className="w-32" placeholder="Label" value={label} onChange={(e) => setLabel(e.target.value)} />
            <div className="relative flex-1">
              <Input aria-label="API token" type={showNew ? 'text' : 'password'} autoComplete="off" spellCheck={false} placeholder="sk-or-..." value={key} onChange={(e) => setKey(e.target.value)} className="pr-9" />
              <button type="button" aria-label={showNew ? 'Hide token' : 'Show token'} aria-pressed={showNew} onClick={() => setShowNew((v) => !v)} className="absolute right-2 top-2.5 text-muted-foreground hover:text-foreground">{showNew ? <EyeOff className="size-4" /> : <Eye className="size-4" />}</button>
            </div>
            <Button type="submit" disabled={!key.trim()}>Add key</Button>
          </form>
        </section>
          </div>
        )}
        {sec === 'appearance' && (
          <div className="glass space-y-4 rounded-2xl border border-border p-5">
            <div><h2 className="text-lg font-semibold">Appearance</h2><p className="text-sm text-muted-foreground">Pick a theme, a font and a text size. Changes apply instantly and are remembered in this browser.</p></div>
            <AppearanceSection />
          </div>
        )}
        {sec === 'memory' && (
          <div className="glass space-y-4 rounded-2xl border border-border p-5">
            <div><h2 className="text-lg font-semibold">Memory</h2><p className="text-sm text-muted-foreground">DocBrain keeps its own notes from answers so related questions get better over time.</p></div>
            <MemorySection settings={s} onSettings={setS} />
          </div>
        )}
        {sec === 'mcp' && (
          <div className="glass space-y-4 rounded-2xl border border-border p-5">
            <div><h2 className="text-lg font-semibold">MCP</h2><p className="text-sm text-muted-foreground">Model Context Protocol: let Claude Code, Claude Desktop or any MCP app use your documents.</p></div>
            <McpSection settings={s} onSettings={setS} />
          </div>
        )}
        {sec === 'activity' && (
          <div className="glass space-y-4 rounded-2xl border border-border p-5">
            <div><h2 className="text-lg font-semibold">Data & activity</h2><p className="text-sm text-muted-foreground">What is stored here and how it has been used.</p></div>
            <ActivitySection settings={s} onSettings={setS} />
          </div>
        )}
        {sec === 'account' && (
          <div className="glass space-y-4 rounded-2xl border border-border p-5">
            <div><h2 className="text-lg font-semibold">Account</h2><p className="text-sm text-muted-foreground">Who is signed in on this browser.</p></div>
            <AccountSection />
          </div>
        )}
        {sec === 'usage' && (
          <div className="glass space-y-4 rounded-2xl border border-border p-5">
            <div><h2 className="text-lg font-semibold">Usage</h2><p className="text-sm text-muted-foreground">Real-time tokens and credit used versus remaining, per key.</p></div>
        <section className="space-y-2">
          <UsagePanel />
        </section>
          </div>
        )}
        {sec === 'model' && (
          <div className="glass space-y-4 rounded-2xl border border-border p-5">
            <div><h2 className="text-lg font-semibold">Models</h2><p className="text-sm text-muted-foreground">Let DocBrain choose the best model for each question, or pin one yourself.</p></div>
        <section className="space-y-2">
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
          </div>
        )}
        {msg && <p role="status" className="text-sm text-muted-foreground">{msg}</p>}
      </div>
    </div>
  )
}
