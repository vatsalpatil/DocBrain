import { useState } from 'react'
import { resetUsage, saveSettings, type Usage } from '@/api'
import { fmt, useUsage } from '@/lib/useUsage'

/** What the donut measures. A real credit cap from OpenRouter wins; otherwise the token budget the user set; otherwise nothing to compare against. */
export function usageSummary(u: Usage) {
  const capped = u.keys.filter((k) => k.enabled && k.remote.ok && k.remote.limit)
  if (capped.length) {
    const total = capped.reduce((a, k) => a + (k.remote.limit ?? 0), 0)
    const used = Math.min(total, capped.reduce((a, k) => a + (k.remote.usage ?? 0), 0))
    return { kind: 'credit' as const, used, total, remaining: total - used, pct: total ? (used / total) * 100 : 0 }
  }
  if (u.token_budget > 0) {
    const used = u.total_tokens
    return { kind: 'tokens' as const, used, total: u.token_budget, remaining: Math.max(0, u.token_budget - used), pct: Math.min(100, (used / u.token_budget) * 100) }
  }
  return null
}

const R = 52, C = 2 * Math.PI * R
export function Donut({ pct, size = 150 }: { pct: number; size?: number }) {
  const color = pct >= 90 ? '#ef4444' : pct >= 75 ? '#f59e0b' : 'var(--color-primary)'
  return (
    <svg width={size} height={size} viewBox="0 0 140 140" role="img" aria-label={`${pct.toFixed(1)} percent used, ${(100 - pct).toFixed(1)} percent remaining`}>
      <circle cx="70" cy="70" r={R} fill="none" stroke="var(--color-muted)" strokeWidth="16" />
      <circle cx="70" cy="70" r={R} fill="none" stroke={color} strokeWidth="16" strokeLinecap="butt" strokeDasharray={`${(pct / 100) * C} ${C}`} transform="rotate(-90 70 70)" style={{ transition: 'stroke-dasharray .6s ease, stroke .3s' }} />
      <text x="70" y="68" textAnchor="middle" fontSize="24" fontWeight="700" fill="var(--color-foreground)">{pct.toFixed(pct < 10 ? 1 : 0)}%</text>
      <text x="70" y="86" textAnchor="middle" fontSize="10" fill="var(--color-muted-foreground)">used</text>
    </svg>
  )
}

export function UsageDonut({ editable = true }: { editable?: boolean }) {
  const u = useUsage(3000)
  const [val, setVal] = useState('')
  const [msg, setMsg] = useState('')
  if (!u) return <p className="text-sm text-muted-foreground">Loading usage…</p>
  const s = usageSummary(u)
  const money = (n: number) => `$${n.toFixed(4)}`
  const f = (n: number) => (s?.kind === 'credit' ? money(n) : `${fmt(n)} tokens`)
  const refresh = () => window.dispatchEvent(new Event('usage-changed'))
  const save = async (n: number) => { try { await saveSettings({ token_budget: n }); setMsg(n ? 'Budget saved.' : 'Budget removed.'); setVal(''); refresh() } catch (e) { setMsg((e as Error).message) } }

  return (
    <div className="flex flex-wrap items-center gap-5 rounded-xl border border-border bg-muted/40 p-4">
      <div className="shrink-0">
        {s ? <Donut pct={s.pct} /> : (
          <svg width="150" height="150" viewBox="0 0 140 140" role="img" aria-label="No limit set"><circle cx="70" cy="70" r={R} fill="none" stroke="var(--color-muted)" strokeWidth="16" strokeDasharray="4 6" /><text x="70" y="68" textAnchor="middle" fontSize="13" fontWeight="600" fill="var(--color-foreground)">No limit</text><text x="70" y="85" textAnchor="middle" fontSize="10" fill="var(--color-muted-foreground)">set a budget</text></svg>
        )}
      </div>
      <div className="min-w-0 flex-1 space-y-2 text-sm">
        {s ? (
          <>
            <p className="text-xs uppercase text-muted-foreground">{s.kind === 'credit' ? 'API credit (from OpenRouter)' : 'Token budget (this app)'}</p>
            <ul className="space-y-1">
              <li className="flex items-center gap-2"><span className="size-3 rounded-sm" style={{ background: s.pct >= 90 ? '#ef4444' : s.pct >= 75 ? '#f59e0b' : 'var(--color-primary)' }} />Used <b className="ml-auto">{f(s.used)}</b><span className="w-14 text-right text-muted-foreground">{s.pct.toFixed(1)}%</span></li>
              <li className="flex items-center gap-2"><span className="size-3 rounded-sm bg-muted ring-1 ring-border" />Remaining <b className="ml-auto">{f(s.remaining)}</b><span className="w-14 text-right text-muted-foreground">{(100 - s.pct).toFixed(1)}%</span></li>
              <li className="flex items-center gap-2 text-muted-foreground"><span className="size-3" />Total limit <span className="ml-auto">{f(s.total)}</span><span className="w-14" /></li>
            </ul>
            {s.pct >= 90 && <p role="alert" className="text-xs text-red-400">Almost out - DocBrain will switch to your next key when one is exhausted.</p>}
          </>
        ) : (
          <p className="text-muted-foreground">Your key has no spending cap, so OpenRouter reports no remaining balance. Used so far: <b className="text-foreground">{fmt(u.total_tokens)}</b> tokens. Set a token budget to see used vs remaining.</p>
        )}
        {editable && (
          <form className="flex flex-wrap items-center gap-2" onSubmit={(e) => { e.preventDefault(); const n = Math.round(Number(val)); if (n > 0) save(n) }}>
            <input aria-label="Token budget" inputMode="numeric" value={val} onChange={(e) => setVal(e.target.value.replace(/[^\d]/g, ''))} placeholder={u.token_budget ? `Budget: ${u.token_budget.toLocaleString()} tokens` : 'Token budget, e.g. 1000000'} className="h-8 w-52 rounded-md border border-border bg-background px-2 text-xs" />
            <button type="submit" disabled={!val} className="h-8 rounded-md bg-primary px-3 text-xs text-white disabled:opacity-50">Set budget</button>
            {u.token_budget > 0 && <button type="button" onClick={() => save(0)} className="h-8 rounded-md border border-border px-3 text-xs hover:bg-muted">Remove</button>}
            <button type="button" onClick={async () => { await resetUsage(); setMsg('Usage counters reset.'); refresh() }} className="h-8 rounded-md border border-border px-3 text-xs hover:bg-muted">Reset used</button>
          </form>
        )}
        {msg && <p role="status" className="text-xs text-muted-foreground">{msg}</p>}
      </div>
    </div>
  )
}
