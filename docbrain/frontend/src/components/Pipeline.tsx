import { ArrowRight, type LucideIcon } from 'lucide-react'

export type Step = { icon: LucideIcon; title: string; text: string }

/** A horizontal pipeline of steps with animated connectors (stacks vertically on small screens). */
export function Pipeline({ steps, color, note }: { steps: Step[]; color: string; note?: string }) {
  return (
    <div>
      <ol className="flex flex-col items-stretch gap-2 lg:flex-row lg:items-stretch">
        {steps.map((s, i) => (
          <li key={s.title} className="flex min-w-0 flex-1 items-stretch gap-2 lg:flex-col lg:gap-0">
            <div className="flex min-w-0 flex-1 flex-col gap-2 rounded-xl border p-3" style={{ borderColor: color + '66', background: `linear-gradient(160deg, ${color}1f, transparent 70%)` }}>
              <span className="flex items-center gap-2">
                <span className="grid size-8 place-items-center rounded-lg" style={{ background: color + '26', color }}><s.icon className="size-4" /></span>
                <span className="text-xs font-bold tabular-nums" style={{ color }}>{String(i + 1).padStart(2, '0')}</span>
              </span>
              <h4 className="text-sm font-semibold leading-tight">{s.title}</h4>
              <p className="text-xs text-muted-foreground">{s.text}</p>
            </div>
            {i < steps.length - 1 && (
              <span className="hidden items-center justify-center py-1 lg:hidden" />
            )}
          </li>
        ))}
      </ol>
      <div className="relative mt-3 hidden h-1 overflow-hidden rounded-full lg:block" style={{ background: color + '22' }} aria-hidden="true">
        <span className="pipe-glow absolute inset-y-0 w-1/4 rounded-full" style={{ background: `linear-gradient(90deg, transparent, ${color}, transparent)` }} />
      </div>
      {note && <p className="mt-3 flex items-start gap-2 rounded-lg border border-dashed p-2 text-xs text-muted-foreground" style={{ borderColor: color + '66' }}><ArrowRight className="mt-0.5 size-3.5 shrink-0" style={{ color }} />{note}</p>}
    </div>
  )
}
