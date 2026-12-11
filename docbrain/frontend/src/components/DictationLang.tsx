import { Check, Languages } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { cn } from '@/lib/utils'

export const DICT_LANGS = [{ id: 'auto', short: 'Auto', label: 'Auto', sub: 'browser language' }, { id: 'en', short: 'EN', label: 'English', sub: 'English' },
  { id: 'hi', short: 'हि', label: 'हिन्दी', sub: 'Hindi' }, { id: 'gu', short: 'ગુ', label: 'ગુજરાતી', sub: 'Gujarati' }, { id: 'mr', short: 'म', label: 'मराठी', sub: 'Marathi' }]

/** Which language you will speak. Hindi and Gujarati are typed in their own script. */
export function DictationLang({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const off = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false) }
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', off); document.addEventListener('keydown', esc)
    return () => { document.removeEventListener('mousedown', off); document.removeEventListener('keydown', esc) }
  }, [open])
  const cur = DICT_LANGS.find((l) => l.id === value) ?? DICT_LANGS[0]
  return (
    <div ref={box} className="relative">
      <button type="button" aria-haspopup="menu" aria-expanded={open} aria-label={`Speech language: ${cur.sub}`} title={`Speech language: ${cur.sub}`} onClick={() => setOpen((o) => !o)}
        className="flex h-9 items-center gap-1 rounded-xl px-2 text-xs font-medium text-muted-foreground hover:bg-muted hover:text-foreground"><Languages className="size-4" />{cur.short}</button>
      {open && (
        <div role="menu" className="glass absolute bottom-full right-0 z-30 mb-2 w-48 rounded-xl border border-border bg-card p-1.5 shadow-xl">
          <p className="px-2 pb-1 pt-0.5 text-[11px] uppercase tracking-wide text-muted-foreground">Speak in</p>
          {DICT_LANGS.map((l) => (
            <button key={l.id} role="menuitemradio" aria-checked={value === l.id} onClick={() => { onChange(l.id); setOpen(false) }} className={cn('flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-sm hover:bg-muted', value === l.id && 'text-primary')}>
              <span className="flex-1"><span className="block font-medium" lang={l.id === 'auto' || l.id === 'en' ? undefined : l.id}>{l.label}</span><span className="block text-[11px] text-muted-foreground">{l.sub}</span></span>{value === l.id && <Check className="size-4" />}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
