import { useEffect, useState } from 'react'
import { clearActivity, getActivity, saveSettings, type Activity, type Settings } from '@/api'
import { Button } from '@/components/ui/button'
import { confirmAction } from '@/lib/confirm'

const mb = (b: number) => (b > 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1e3))} KB`)
const LABEL: Record<string, string> = { ask: 'Question', web: 'Web search', upload: 'Upload', mcp: 'MCP call' }

/** What is stored and how the app has been used. Everything stays in this server's database; tracking can be switched off and cleared. */
export function ActivitySection({ settings, onSettings }: { settings: Settings | null; onSettings: (s: Settings) => void }) {
  const [a, setA] = useState<Activity | null>(null)
  const [err, setErr] = useState('')
  const load = () => getActivity().then(setA).catch((e) => setErr((e as Error).message))
  useEffect(() => { void load() }, [settings?.tracking])
  const ev = a?.summary.events ?? {}
  const cards: [string, string][] = a ? [
    ['Documents', String(a.summary.documents)], ['Folders', String(a.summary.folders)], ['Stored text', `${(a.summary.characters / 1000).toFixed(0)}k chars`],
    ['Storage used', mb(a.summary.storage_bytes)], ['Memory notes', String(a.summary.memory_notes)],
    ['Questions', `${ev.ask?.n ?? 0} (${ev.ask?.today ?? 0} today)`], ['Tokens used', (ev.ask?.tokens ?? 0).toLocaleString()],
    ['Web searches', String(ev.web?.n ?? 0)], ['MCP calls', String(ev.mcp?.n ?? 0)], ['Uploads', String(ev.upload?.n ?? 0)],
  ] : []
  return (
    <div className="space-y-4">
      <label className="flex items-start gap-3 text-sm">
        <input type="checkbox" className="mt-1 size-4 accent-[var(--color-primary)]" checked={settings?.tracking ?? true} onChange={async (e) => onSettings(await saveSettings({ tracking: e.target.checked }))} />
        <span><b>Track activity</b><br /><span className="text-muted-foreground">Keeps a local log of questions (first 160 characters), uploads, web searches and MCP calls, with tokens and time. Nothing is sent anywhere. The newest 2,000 entries are kept.</span></span>
      </label>
      {err && <p role="alert" className="text-sm text-red-400">{err}</p>}
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
        {cards.map(([k, v]) => <div key={k} className="rounded-xl border border-border bg-card/60 p-3"><p className="text-xs text-muted-foreground">{k}</p><p className="text-base font-semibold">{v}</p></div>)}
      </div>
      <div className="flex items-center justify-between text-sm text-muted-foreground">
        <span>Recent activity</span>
        {!!a?.recent.length && <Button variant="outline" size="sm" onClick={async () => { if (await confirmAction({ title: 'Clear the activity log?', message: 'The list of questions, uploads, web searches and MCP calls is erased. Your documents are not affected.', confirmLabel: 'Clear log' })) { await clearActivity(); void load() } }}>Clear log</Button>}
      </div>
      <ul className="divide-y divide-border rounded-xl border border-border text-sm">
        {a?.recent.map((r, i) => (
          <li key={i} className="flex items-baseline gap-3 px-3 py-2">
            <span className="w-20 shrink-0 text-xs text-muted-foreground">{new Date(r.ts * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}</span>
            <span className="w-24 shrink-0 text-xs font-medium text-primary">{LABEL[r.kind] ?? r.kind}</span>
            <span className="min-w-0 flex-1 truncate">{r.detail}</span>
            {!!r.tokens && <span className="shrink-0 text-xs text-muted-foreground">{r.tokens.toLocaleString()} tok · {(r.ms / 1000).toFixed(1)}s</span>}
          </li>
        ))}
        {!a?.recent.length && <li className="p-4 text-center text-muted-foreground">{settings?.tracking === false ? 'Tracking is off.' : 'Nothing recorded yet.'}</li>}
      </ul>
    </div>
  )
}
