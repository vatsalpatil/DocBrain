import { ChevronDown, FileText, Folder as FolderIcon, Globe2, Search, X } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import type { Doc, Folder } from '@/api'

/** "Work on" picker: all documents, one folder, or one file. */
export function ScopePicker({ docs, folders, folder, docId, onPick }: { docs: Doc[]; folders: Folder[]; folder: number | null; docId: number | null; onPick: (folder: number | null, docId: number | null) => void }) {
  const [open, setOpen] = useState(false)
  const [q, setQ] = useState('')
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
  const dl = useMemo(() => docs.filter((d) => !needle || d.name.toLowerCase().includes(needle)).slice(0, 60), [docs, needle])
  const doc = docs.find((d) => d.id === docId)
  const label = doc ? doc.name : folder != null ? path(folder) || 'Folder' : 'All documents'
  const Icon = doc ? FileText : folder != null ? FolderIcon : Globe2
  const pick = (f: number | null, d: number | null) => { onPick(f, d); setOpen(false); setQ('') }
  const item = 'flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm hover:bg-muted'
  return (
    <div ref={box} className="relative mb-1.5 flex items-center gap-2 text-xs text-muted-foreground">
      <span>Work on</span>
      <button type="button" aria-haspopup="listbox" aria-expanded={open} onClick={() => setOpen((o) => !o)} className="flex max-w-[16rem] items-center gap-1.5 rounded-full border border-border bg-card px-2.5 py-1 text-foreground hover:border-primary/60">
        <Icon className="size-3.5 shrink-0 text-accent" /><span className="truncate">{label}</span><ChevronDown className="size-3.5 shrink-0" />
      </button>
      {(doc || folder != null) && <button type="button" aria-label="Back to all documents" onClick={() => pick(null, null)} className="rounded-full p-1 hover:bg-muted hover:text-foreground"><X className="size-3.5" /></button>}
      {open && (
        <div role="listbox" aria-label="Choose what to work on" className="glass absolute bottom-full left-0 z-30 mb-2 w-80 max-w-[90vw] rounded-xl border border-border bg-card p-2 shadow-xl">
          <label className="relative mb-2 block"><Search className="absolute left-2 top-2 size-4" /><input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search folders and files" className="w-full rounded-md border border-border bg-background py-1.5 pl-8 pr-2 text-sm text-foreground outline-none focus:border-primary" /></label>
          <div className="max-h-64 overflow-auto text-foreground">
            {!needle && <button role="option" aria-selected={!doc && folder == null} className={item} onClick={() => pick(null, null)}><Globe2 className="size-4 text-accent" />All documents</button>}
            {!!fl.length && <p className="px-2 pt-2 text-[11px] uppercase tracking-wide text-muted-foreground">Folders</p>}
            {fl.map(({ f, p }) => <button key={'f' + f.id} role="option" aria-selected={!doc && folder === f.id} className={item} onClick={() => pick(f.id, null)}><FolderIcon className="size-4 text-accent" /><span className="truncate">{p}</span></button>)}
            {!!dl.length && <p className="px-2 pt-2 text-[11px] uppercase tracking-wide text-muted-foreground">Files</p>}
            {dl.map((d) => <button key={'d' + d.id} role="option" aria-selected={docId === d.id} className={item} onClick={() => pick(null, d.id)}><FileText className="size-4 text-accent" /><span className="truncate">{d.name}</span><span className="ml-auto text-[10px] uppercase text-muted-foreground">{d.kind}</span></button>)}
            {!fl.length && !dl.length && <p className="px-2 py-3 text-center text-sm text-muted-foreground">No matches</p>}
          </div>
        </div>
      )}
    </div>
  )
}
