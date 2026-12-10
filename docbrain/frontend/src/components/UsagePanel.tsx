import { cn } from '@/lib/utils'
import { fmt, useUsage } from '@/lib/useUsage'
import { UsageDonut } from '@/components/UsageDonut'

/** Live per-key token / credit stats. Remaining vs used comes from OpenRouter; token counts are measured locally. */
export function UsagePanel() {
  const u = useUsage(2000)
  if (!u) return <p className="text-sm text-muted-foreground">Loading usage…</p>
  if (!u.keys.length) return <p className="text-sm text-muted-foreground">Add a key to see usage.</p>
  return (
    <div className="space-y-2" aria-live="polite">
      <UsageDonut />
      {u.keys.map((k) => {
        const r = k.remote
        const pct = r.ok && r.limit ? Math.min(100, ((r.usage ?? 0) / r.limit) * 100) : null
        return (
          <div key={k.id} className="rounded-lg border border-border bg-muted/50 p-3 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="font-medium text-sm">{k.label}</span>
              <span className={cn('rounded-full px-2 py-0.5', !k.enabled ? 'bg-muted text-muted-foreground' : k.exhausted ? 'bg-amber-500/15 text-amber-300' : !r.ok ? 'bg-red-500/15 text-red-300' : 'bg-green-500/15 text-green-400')}>
                {!k.enabled ? 'disabled' : k.exhausted ? 'limit reached - resting' : !r.ok ? r.error : 'active'}
              </span>
            </div>
            {pct != null && (
              <div className="mt-2">
                <div className="h-1.5 overflow-hidden rounded-full bg-border"><div className={cn('h-full', pct > 90 ? 'bg-red-500' : 'bg-gradient-to-r from-primary to-accent')} style={{ width: `${pct}%` }} /></div>
                <p className="mt-1 text-muted-foreground">Credit used ${r.usage?.toFixed(4)} of ${r.limit} · <b className="text-foreground">${r.remaining?.toFixed(4)}</b> available</p>
              </div>
            )}
            {r.ok && pct == null && <p className="mt-1 text-muted-foreground">{r.limit == null ? 'No spending cap' : ''}{r.free_tier ? ' · free tier' : ''} · account usage ${r.usage?.toFixed(4)}{r.daily != null ? ` ($${r.daily.toFixed(4)} today)` : ''}</p>}
            <p className="mt-1 text-muted-foreground">
              This app: <b className="text-foreground">{fmt(k.prompt_tokens + k.completion_tokens)}</b> tokens ({fmt(k.prompt_tokens)} in · {fmt(k.completion_tokens)} out) · {k.requests} requests{k.errors ? ` · ${k.errors} errors` : ''}
            </p>
          </div>
        )
      })}
    </div>
  )
}
