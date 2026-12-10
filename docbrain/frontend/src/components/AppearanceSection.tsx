import { useState } from 'react'
import { applyAppearance, DARK_THEMES, FONTS, LIGHT_THEMES, loadAppearance, SIZES, type Theme } from '@/lib/appearance'
import { cn } from '@/lib/utils'

const applyAmbient = (on: boolean) => { document.documentElement.dataset.ambient = on ? 'on' : 'off'; localStorage.setItem('ambient', on ? 'on' : 'off') }
if (typeof document !== 'undefined') applyAmbient(localStorage.getItem('ambient') !== 'off')

export function AppearanceSection() {
  const [ambient, setAmbient] = useState(() => localStorage.getItem('ambient') !== 'off')
  const [a, setA] = useState(loadAppearance)
  const set = (patch: Partial<typeof a>) => setA((cur) => { const n = { ...cur, ...patch }; queueMicrotask(() => applyAppearance(n)); return n })

  const group = (title: string, themes: Theme[]) => (
    <div>
      <p className="mb-1 text-xs text-muted-foreground">{title}</p>
      <div className="grid grid-cols-5 gap-2" role="radiogroup" aria-label={title}>
        {themes.map((t) => (
          <button key={t.id} type="button" role="radio" aria-checked={a.theme === t.id} aria-label={`${t.name} theme`} title={t.name} onClick={() => set({ theme: t.id })}
            className={cn('overflow-hidden rounded-lg border text-left transition', a.theme === t.id ? 'border-primary ring-2 ring-primary' : 'border-border hover:border-muted-foreground')}>
            <span className="flex h-8" style={{ background: t.bg }}>
              <span className="m-1.5 w-1/3 rounded" style={{ background: t.card, boxShadow: `inset 0 0 0 1px ${t.border}` }} />
              <span className="my-1.5 mr-1 flex-1 space-y-1"><span className="block h-2 rounded" style={{ background: t.primary }} /><span className="block h-2 w-2/3 rounded" style={{ background: t.accent }} /></span>
            </span>
            <span className="block truncate px-1.5 py-1 text-[11px]">{t.name}</span>
          </button>
        ))}
      </div>
    </div>
  )

  return (
    <section className="space-y-4">
      {group('Dark themes', DARK_THEMES)}
      {group('Light themes', LIGHT_THEMES)}
      <div>
        <p className="mb-1 text-xs text-muted-foreground">Font</p>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-5" role="radiogroup" aria-label="Font">
          {FONTS.map((f) => (
            <button key={f.id} type="button" role="radio" aria-checked={a.font === f.id} onClick={() => set({ font: f.id })} style={{ fontFamily: f.stack }}
              className={cn('rounded-lg border px-2 py-1.5 text-left transition', a.font === f.id ? 'border-primary bg-primary/15 ring-2 ring-primary' : 'border-border hover:bg-muted')}>
              <span className="block text-lg leading-tight">Aa</span><span className="block truncate text-[11px]">{f.name}</span>
            </button>
          ))}
        </div>
      </div>
      <label className="flex cursor-pointer items-center gap-3 rounded-lg border border-border p-3 text-sm">
        <input type="checkbox" checked={ambient} onChange={(e) => { setAmbient(e.target.checked); applyAmbient(e.target.checked) }} className="size-4 accent-[var(--color-primary)]" />
        <span><b>Animations</b><span className="block text-xs text-muted-foreground">Calm background movement, flowing diagram lines and pulsing indicators. Turn off to save battery.</span></span>
      </label>
      <div>
        <p className="mb-1 text-xs text-muted-foreground">Text size</p>
        <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="Text size">
          {SIZES.map((z) => (
            <button key={z.id} type="button" role="radio" aria-checked={a.size === z.id} onClick={() => set({ size: z.id })}
              className={cn('rounded-md border px-3 py-1 text-xs', a.size === z.id ? 'border-primary bg-primary/15' : 'border-border hover:bg-muted')}>{z.name}</button>
          ))}
          <button type="button" onClick={() => set({ theme: 'midnight', font: 'system', size: 'md' })} className="ml-auto rounded-md border border-border px-3 py-1 text-xs hover:bg-muted">Reset</button>
        </div>
      </div>
    </section>
  )
}
