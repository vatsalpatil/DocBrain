import { ExternalLink, KeyRound } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { Usage } from '@/api'
import { Donut, usageSummary } from '@/components/UsageDonut'
import { fmt } from '@/lib/useUsage'
import { cn } from '@/lib/utils'

const tone = (pct: number) => (pct >= 90 ? '#ef4444' : pct >= 75 ? '#f59e0b' : 'var(--color-primary)')
const R = 7
const C = 2 * Math.PI * R

/** Header badge: a tiny donut + token count. Click for a short usage card with the full donut. */
export function UsageBadge({ usage, live, onSettings }: { usage: Usage; live: number; onSettings: () => void }) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const off = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false) }
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', off)
    document.addEventListener('keydown', esc)
    return () => { document.removeEventListener('mousedown', off); document.removeEventListener('keydown', esc) }
  }, [open])
  const s = usageSummary(usage)
  const f = (n: number) => (s?.kind === 'credit' ? `$${n.toFixed(4)}` : `${fmt(n)} tokens`)
  return (
    <div ref={box} className="relative">
      <button type="button" aria-haspopup="dialog" aria-expanded={open} onClick={() => setOpen((o) => !o)} title="AI usage" className="glass flex items-center gap-2 rounded-full border border-border py-1 pl-2 pr-3 text-xs text-muted-foreground hover:text-foreground">
        <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden="true">
          <circle cx="10" cy="10" r={R} fill="none" stroke="var(--color-muted)" strokeWidth="3.5" />
          {s && <circle cx="10" cy="10" r={R} fill="none" stroke={tone(s.pct)} strokeWidth="3.5" strokeDasharray={`${(s.pct / 100) * C} ${C}`} transform="rotate(-90 10 10)" />}
        </svg>
        <span className={cn('size-2 rounded-full', live ? 'bg-green-400' : 'bg-amber-400')} />
        {fmt(usage.total_tokens)} tokens{s ? ` · ${s.pct.toFixed(0)}%` : ''}
      </button>
      {open && (
        <div role="dialog" aria-label="AI usage" className="glass absolute right-0 top-full z-40 mt-2 w-72 max-w-[90vw] rounded-2xl border border-border bg-card p-4 shadow-xl">
          <div className="flex items-center gap-4">
            {s ? <Donut pct={s.pct} size={112} /> : <div className="grid size-28 shrink-0 place-items-center rounded-full border-4 border-dashed border-border text-center text-xs text-muted-foreground">No limit<br />set</div>}
            <ul className="min-w-0 flex-1 space-y-1.5 text-xs">
              <li><span className="text-muted-foreground">Used</span><br /><b className="text-sm">{s ? f(s.used) : `${fmt(usage.total_tokens)} tokens`}</b></li>
              {s && <li><span className="text-muted-foreground">Remaining</span><br /><b className="text-sm">{f(s.remaining)}</b></li>}
              {s && <li className="text-muted-foreground">of {f(s.total)}</li>}
            </ul>
          </div>
          <p className="mt-3 flex items-center gap-1.5 text-xs text-muted-foreground"><KeyRound className="size-3.5" />{live} of {usage.keys.length} keys ready{!s && ' · set a budget in Settings to see what remains'}</p>
          <button type="button" onClick={() => { setOpen(false); onSettings() }} className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-lg border border-border py-1.5 text-xs hover:bg-muted">Manage in Settings<ExternalLink className="size-3.5" /></button>
        </div>
      )}
    </div>
  )
}
