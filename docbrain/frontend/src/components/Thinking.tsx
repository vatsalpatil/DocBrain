import { Check, ChevronRight, Loader2, Sparkles } from 'lucide-react'
import { useState } from 'react'

export type Step = { title: string; detail?: string }

/** The steps taken to answer: they appear one by one while working, then fold into "Thought for Xs" that can be reopened. */
export function Thinking({ steps, live, ms }: { steps: Step[]; live: boolean; ms?: number }) {
  const [open, setOpen] = useState(false)
  if (!steps.length && !live) return null
  const show = live || open
  return (
    <div className="mb-2 text-sm">
      <button type="button" onClick={() => !live && setOpen((o) => !o)} aria-expanded={show} className="flex items-center gap-1.5 text-muted-foreground hover:text-foreground">
        {live ? <Sparkles className="size-3.5 animate-pulse text-accent" /> : <ChevronRight className={'size-3.5 transition-transform ' + (open ? 'rotate-90' : '')} />}
        <span className={live ? 'thinking-shimmer' : ''}>{live ? 'Thinking' : `Thought${ms ? ` for ${Math.max(1, Math.round(ms / 1000))}s` : ''} \u00b7 ${steps.length} step${steps.length === 1 ? '' : 's'}`}</span>
      </button>
      {show && (
        <ol className="mt-2 ml-1.5 space-y-2 border-l border-border pl-4">
          {steps.map((st, i) => {
            const current = live && i === steps.length - 1
            return (
              <li key={i} className="step-in relative">
                <span className="absolute -left-[1.45rem] top-0.5 grid size-4 place-items-center rounded-full bg-card">{current ? <Loader2 className="size-3 animate-spin text-accent" /> : <Check className="size-3 text-primary" />}</span>
                <p className="font-medium text-foreground">{st.title}</p>
                {st.detail && <p className="text-xs text-muted-foreground">{st.detail}</p>}
              </li>
            )
          })}
        </ol>
      )}
    </div>
  )
}
