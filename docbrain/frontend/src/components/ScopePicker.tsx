import { Check, ChevronRight, FileText, Folder as FolderIcon, Globe2, Plus, Search, X } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import type { Doc, Folder, Scope } from '@/api'

/** "Work on" picker: nothing chosen = all documents; otherwise any mix of folders and files, searched together. */
export function ScopePicker({ docs, folders, scope, onChange }: { docs: Doc[]; folders: Folder[]; scope: Scope; onChange: (s: Scope) => void }) {
  const [open, setOpen] = useState(false)
  const [q, setQ] = useState('')
  const [openIds, setOpenIds] = useState<Set<number>>(new Set())
  const flip = (id: number) => setOpenIds((o) => { const n = new Set(o); if (n.has(id)) n.delete(id); else n.add(id); return n })
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const off = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false) }
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', off); document.addEventListener('keydown', esc)
    return () => { document.removeEventListener('mousedown', off); document.removeEventListener('keydown', esc) }
  }, [open])
  const path = (id: number | null): string => { const f = folders.find((x) => x.id === id); return f ? (f.parent_id ? path(f.parent_id) + ' / ' : '') + f.name : '' }
  const needle = q.trim().toLowerCase()
  const fl = useMemo(() => folders.map((f) => ({ f, p: path(f.id) })).filter((x) => !needle || x.p.toLowerCase().includes(needle)).sort((a, b) => a.p.localeCompare(b.p)), [folders, needle]) // eslint-disable-line react-hooks/exhaustive-deps
  const dl = useMemo(() => docs.filter((d) => !needle || d.name.toLowerCase().includes(needle)).slice(0, 80), [docs, needle])
  const kids = (pid: number | null) => folders.filter((f) => (f.parent_id ?? null) === pid).sort((a, b) => a.name.localeCompare(b.name))
  const filesIn = (fid: number | null) => docs.filter((d) => (d.folder_id ?? null) === fid).sort((a, b) => a.name.localeCompare(b.name))
  const count = (fid: number): number => filesIn(fid).length + kids(fid).reduce((n, c) => n + count(c.id), 0)
  /** Nested tree: click the arrow to open a folder; tick the box to work on it (and everything inside) or on single files. */
  const tree = (pid: number | null, depth: number): React.ReactNode[] => [
    ...kids(pid).flatMap((f) => {
      const on = scope.folders.includes(f.id), isOpen = openIds.has(f.id), has = kids(f.id).length + filesIn(f.id).length > 0
      return [
        <div key={'f' + f.id} role="option" aria-selected={on} aria-expanded={has ? isOpen : undefined} style={{ paddingLeft: depth * 16 }} className="flex items-center">
          <button type="button" aria-label={(isOpen ? 'Collapse ' : 'Open ') + f.name} disabled={!has} onClick={() => flip(f.id)} className="grid size-6 shrink-0 place-items-center rounded hover:bg-muted disabled:opacity-20"><ChevronRight className={'size-4 transition-transform ' + (isOpen ? 'rotate-90' : '')} /></button>
          <button type="button" className={item} onClick={() => toggle('folders', f.id)} onDoubleClick={() => has && flip(f.id)}>{box_(on)}<FolderIcon className="size-4 shrink-0 text-accent" /><span className="truncate">{f.name}</span><span className="ml-auto text-[10px] text-muted-foreground">{count(f.id)}</span></button>
        </div>,
        ...(isOpen ? tree(f.id, depth + 1) : []),
      ]
    }),
    ...filesIn(pid).map((d) => { const on = scope.docs.includes(d.id); return <button key={'d' + d.id} role="option" aria-selected={on} style={{ marginLeft: depth * 16 + 24, width: `calc(100% - ${depth * 16 + 24}px)` }} className={item} onClick={() => toggle('docs', d.id)}>{box_(on)}<FileText className="size-4 shrink-0 text-accent" /><span className="truncate">{d.name}</span><span className="ml-auto text-[10px] uppercase text-muted-foreground">{d.kind}</span></button> }),
  ]
  const all = !scope.folders.length && !scope.docs.length
  const toggle = (key: 'folders' | 'docs', id: number) => onChange({ ...scope, [key]: scope[key].includes(id) ? scope[key].filter((x) => x !== id) : [...scope[key], id] })
  const chip = 'flex max-w-[14rem] items-center gap-1.5 rounded-full border border-primary/50 bg-primary/10 py-1 pl-2.5 pr-1 text-foreground'
  const item = 'flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm hover:bg-muted'
  const box_ = (on: boolean) => <span className={'grid size-4 shrink-0 place-items-center rounded border ' + (on ? 'border-primary bg-primary text-primary-foreground' : 'border-border')}>{on && <Check className="size-3" />}</span>
  return (
    <div ref={box} className="relative mb-1.5 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
      <span>Work on</span>
      {all && <span className="flex items-center gap-1.5 rounded-full border border-border bg-card px-2.5 py-1 text-foreground"><Globe2 className="size-3.5 text-accent" />All documents</span>}
      {scope.folders.map((id) => <span key={'f' + id} className={chip}><FolderIcon className="size-3.5 shrink-0 text-accent" /><span className="truncate">{path(id)}</span><button type="button" aria-label={`Remove folder ${path(id)}`} onClick={() => toggle('folders', id)} className="rounded-full p-0.5 hover:bg-muted"><X className="size-3" /></button></span>)}
      {scope.docs.map((id) => <span key={'d' + id} className={chip}><FileText className="size-3.5 shrink-0 text-accent" /><span className="truncate">{docs.find((d) => d.id === id)?.name}</span><button type="button" aria-label={`Remove file ${docs.find((d) => d.id === id)?.name}`} onClick={() => toggle('docs', id)} className="rounded-full p-0.5 hover:bg-muted"><X className="size-3" /></button></span>)}
      <button type="button" aria-haspopup="listbox" aria-expanded={open} onClick={() => setOpen((o) => !o)} className="flex items-center gap-1 rounded-full border border-dashed border-border px-2.5 py-1 text-foreground hover:border-primary/60"><Plus className="size-3.5" />Add</button>
      {!all && <button type="button" onClick={() => onChange({ folders: [], docs: [] })} className="rounded-full px-2 py-1 hover:bg-muted hover:text-foreground">Use all documents</button>}
      {open && (
        <div role="listbox" aria-multiselectable="true" aria-label="Choose folders and files to work on" className="glass absolute bottom-full left-0 z-30 mb-2 w-80 max-w-[90vw] rounded-xl border border-border bg-card p-2 shadow-xl">
          <label className="relative mb-2 block"><Search className="absolute left-2 top-2 size-4" /><input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search folders and files" className="w-full rounded-md border border-border bg-background py-1.5 pl-8 pr-2 text-sm text-foreground outline-none focus:border-primary" /></label>
          <div className="max-h-64 overflow-auto text-foreground">
            {!needle && tree(null, 0)}
            {!!needle && !!fl.length && <p className="px-2 pt-1 text-[11px] uppercase tracking-wide text-muted-foreground">Folders</p>}
            {!!needle && fl.map(({ f, p }) => { const on = scope.folders.includes(f.id); return <button key={'f' + f.id} role="option" aria-selected={on} className={item} onClick={() => toggle('folders', f.id)}>{box_(on)}<FolderIcon className="size-4 text-accent" /><span className="truncate">{p}</span></button> })}
            {!!needle && !!dl.length && <p className="px-2 pt-2 text-[11px] uppercase tracking-wide text-muted-foreground">Files</p>}
            {!!needle && dl.map((d) => { const on = scope.docs.includes(d.id); return <button key={'d' + d.id} role="option" aria-selected={on} className={item} onClick={() => toggle('docs', d.id)}>{box_(on)}<FileText className="size-4 text-accent" /><span className="truncate">{d.name}</span><span className="ml-auto text-[10px] uppercase text-muted-foreground">{d.kind}</span></button> })}
            {!!needle && !fl.length && !dl.length && <p className="px-2 py-3 text-center text-sm text-muted-foreground">No matches</p>}
          </div>
          <div className="mt-2 flex items-center justify-between border-t border-border pt-2 text-xs text-muted-foreground"><span>{all ? 'All documents' : `${scope.folders.length} folder(s), ${scope.docs.length} file(s)`}</span><button type="button" onClick={() => setOpen(false)} className="rounded-md bg-primary px-3 py-1 text-primary-foreground">Done</button></div>
        </div>
      )}
    </div>
  )
}
