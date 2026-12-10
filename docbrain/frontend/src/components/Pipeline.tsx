import { ArrowRight, type LucideIcon } from 'lucide-react'
import { useEffect, useState } from 'react'

export type Step = { icon: LucideIcon; title: string; text: string }

/** A pipeline of steps. A bright "packet" travels step to step (every step gets the same time), connectors carry moving dashes,
 *  and the step it is on glows. Horizontal on wide screens, vertical on small ones. */
export function Pipeline({ steps, color, note }: { steps: Step[]; color: string; note?: string }) {
  const [on, setOn] = useState(0)
  const [paused, setPaused] = useState(false)
  useEffect(() => {
    if (paused) return
    const t = window.setInterval(() => setOn((v) => (v + 1) % steps.length), 1600)
    return () => window.clearInterval(t)
  }, [paused, steps.length])

  return (
    <div onMouseLeave={() => setPaused(false)}>
      <ol className="flex flex-col items-stretch lg:flex-row lg:items-stretch">
        {steps.map((s, i) => {
          const active = i === on, done = i < on
          return (
            <li key={s.title} className="flex min-w-0 flex-1 flex-col items-stretch lg:flex-row">
              <button type="button" onMouseEnter={() => { setPaused(true); setOn(i) }} onFocus={() => { setPaused(true); setOn(i) }} onClick={() => { setPaused(true); setOn(i) }}
                aria-current={active ? 'step' : undefined}
                className="flex min-w-0 flex-1 flex-col gap-2 rounded-xl border p-3 text-left transition-all duration-500"
                style={{
                  borderColor: active ? color : color + '55', background: `linear-gradient(160deg, ${color}${active ? '38' : done ? '24' : '12'}, transparent 70%)`,
                  boxShadow: active ? `0 0 0 1px ${color}, 0 8px 28px -8px ${color}` : 'none', transform: active ? 'translateY(-3px)' : 'none',
                }}>
                <span className="flex items-center gap-2">
                  <span className="relative grid size-8 place-items-center rounded-lg" style={{ background: color + (active ? '40' : '26'), color }}>
                    {active && <span className="absolute inset-0 animate-ping rounded-lg opacity-40" style={{ background: color }} />}
                    <s.icon className="relative size-4" />
                  </span>
                  <span className="text-xs font-bold tabular-nums" style={{ color }}>{String(i + 1).padStart(2, '0')}</span>
                </span>
                <h4 className="break-words text-sm font-semibold leading-tight">{s.title}</h4>
                <p className="break-words text-xs text-muted-foreground">{s.text}</p>
              </button>
              {i < steps.length - 1 && (
                <>
                  {/* connector: vertical on small screens, horizontal on wide ones; dashes always flow forward, a dot rides it while the packet crosses */}
                  <svg className="mx-auto h-7 w-6 shrink-0 lg:hidden" viewBox="0 0 24 28" aria-hidden="true">
                    <line x1="12" y1="2" x2="12" y2="22" stroke={color} strokeWidth="2" strokeDasharray="4 4" strokeOpacity={i < on ? 1 : 0.45} className="flow-dash" />
                    <path d="M7 20 L12 27 L17 20" fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                    {i === on && <circle cx="12" r="3.5" fill={color}><animate attributeName="cy" values="2;24" dur="1.6s" repeatCount="indefinite" /></circle>}
                  </svg>
                  <svg className="hidden h-auto w-7 shrink-0 self-center lg:block" viewBox="0 0 28 24" aria-hidden="true">
                    <line x1="2" y1="12" x2="22" y2="12" stroke={color} strokeWidth="2" strokeDasharray="4 4" strokeOpacity={i < on ? 1 : 0.45} className="flow-dash" />
                    <path d="M20 7 L27 12 L20 17" fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                    {i === on && <circle cy="12" r="3.5" fill={color}><animate attributeName="cx" values="2;24" dur="1.6s" repeatCount="indefinite" /></circle>}
                  </svg>
                </>
              )}
            </li>
          )
        })}
      </ol>
      <div className="mt-3 flex items-center gap-1.5" aria-hidden="true">
        {steps.map((_, i) => <span key={i} className="h-1 flex-1 rounded-full transition-colors duration-500" style={{ background: i <= on ? color : color + '26' }} />)}
      </div>
      {note && <p className="mt-3 flex items-start gap-2 rounded-lg border border-dashed p-2 text-xs text-muted-foreground" style={{ borderColor: color + '66' }}><ArrowRight className="mt-0.5 size-3.5 shrink-0" style={{ color }} />{note}</p>}
    </div>
  )
}
