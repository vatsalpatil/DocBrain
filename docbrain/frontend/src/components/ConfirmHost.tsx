import { AlertTriangle } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { onConfirmRequest, type ConfirmOptions } from '@/lib/confirm'
import { cn } from '@/lib/utils'

/** The confirmation dialog. Mount once near the root. Cancel is focused first, Escape or a click outside cancels. */
export function ConfirmHost() {
  const [p, setP] = useState<(ConfirmOptions & { resolve: (ok: boolean) => void }) | null>(null)
  const cancel = useRef<HTMLButtonElement>(null)
  useEffect(() => onConfirmRequest(setP), [])
  useEffect(() => {
    if (!p) return
    cancel.current?.focus()
    const k = (e: KeyboardEvent) => { if (e.key === 'Escape') p.resolve(false) }
    document.addEventListener('keydown', k)
    return () => document.removeEventListener('keydown', k)
  }, [p])
  if (!p) return null
  const danger = p.danger !== false
  return (
    <div className="fixed inset-0 z-[100] grid place-items-center bg-black/60 p-4 backdrop-blur-sm" onMouseDown={(e) => { if (e.target === e.currentTarget) p.resolve(false) }}>
      <div role="alertdialog" aria-modal="true" aria-labelledby="confirm-title" aria-describedby="confirm-msg" className="glass w-full max-w-sm rounded-2xl border border-border bg-card p-5 shadow-2xl">
        <div className="flex items-start gap-3">
          <span className={cn('grid size-10 shrink-0 place-items-center rounded-full', danger ? 'bg-red-500/15 text-red-400' : 'bg-primary/15 text-primary')}><AlertTriangle className="size-5" /></span>
          <div className="min-w-0">
            <h2 id="confirm-title" className="text-base font-semibold">{p.title}</h2>
            {p.message && <p id="confirm-msg" className="mt-1 text-sm text-muted-foreground">{p.message}</p>}
          </div>
        </div>
        <div className="mt-5 flex justify-end gap-2">
          <button ref={cancel} type="button" onClick={() => p.resolve(false)} className="rounded-lg border border-border px-4 py-2 text-sm hover:bg-muted">Cancel</button>
          <button type="button" onClick={() => p.resolve(true)} className={cn('rounded-lg px-4 py-2 text-sm font-medium text-white', danger ? 'bg-red-600 hover:bg-red-500' : 'bg-primary hover:opacity-90')}>{p.confirmLabel ?? 'Delete'}</button>
        </div>
      </div>
    </div>
  )
}
