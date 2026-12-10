import { Eye, ChevronDown, ChevronRight, FileText, Folder as FolderIcon, FolderOpen, FolderPlus, Layers, Pencil, Trash2, Upload } from 'lucide-react'
import { useMemo, useRef, useState } from 'react'
import { ACCEPT, MAX_MB, createFolder, deleteDoc, deleteFolder, moveDoc, moveFolder, renameFolder, upload, type Doc, type Folder } from '@/api'
import { cn } from '@/lib/utils'

type Props = {
  docs: Doc[]; folders: Folder[]; selected: number | null; folder: number | null
  onSelect: (id: number) => void; onView: (id: number) => void; onFolder: (id: number | null) => void; onChange: () => void
}

const DRAG = 'application/x-docbrain'

export function Sidebar({ docs, folders, selected, folder, onSelect, onView, onFolder, onChange }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [errors, setErrors] = useState<string[]>([])
  const [open, setOpen] = useState<Set<number>>(new Set())
  const [editing, setEditing] = useState<{ id: number | 'new'; parent: number | null } | null>(null)
  const [over, setOver] = useState<number | 'root' | null>(null)

  const kids = useMemo(() => {
    const m = new Map<number | null, Folder[]>()
    folders.forEach((f) => m.set(f.parent_id, [...(m.get(f.parent_id) ?? []), f]))
    return m
  }, [folders])
  const counts = useMemo(() => {
    const direct = new Map<number | null, number>()
    docs.forEach((d) => direct.set(d.folder_id, (direct.get(d.folder_id) ?? 0) + 1))
    const total = (id: number): number => (direct.get(id) ?? 0) + (kids.get(id) ?? []).reduce((a, f) => a + total(f.id), 0)
    return total
  }, [docs, kids])

  const guard = async (f: () => Promise<unknown>) => { try { await f(); onChange() } catch (e) { setErrors([(e as Error).message]) } }
  const toggle = (id: number) => setOpen((s) => { const n = new Set(s); n.has(id) ? n.delete(id) : n.add(id); return n })

  async function handle(files: FileList | File[], target: number | null = folder) {
    setBusy(true); setErrors([])
    for (const f of Array.from(files)) {
      try { await upload(f, target) } catch (e) { setErrors((x) => [...x, `${f.name}: ${(e as Error).message.replace(`${f.name}: `, '')}`]) }
    }
    setBusy(false); onChange()
  }

  function drop(e: React.DragEvent, target: number | null) {
    e.preventDefault(); e.stopPropagation(); setOver(null)
    const raw = e.dataTransfer.getData(DRAG)
    if (raw) {
      const [kind, id] = raw.split(':')
      if (kind === 'doc') guard(() => moveDoc(Number(id), target))
      else if (Number(id) !== target) guard(() => moveFolder(Number(id), target))
    } else if (e.dataTransfer.files.length) handle(e.dataTransfer.files, target)
    if (target != null) setOpen((s) => new Set(s).add(target))
  }
  const dropProps = (target: number | null) => ({
    onDragOver: (e: React.DragEvent) => { e.preventDefault(); setOver(target ?? 'root') },
    onDragLeave: () => setOver(null),
    onDrop: (e: React.DragEvent) => drop(e, target),
  })

  function NameInput({ initial, onDone }: { initial: string; onDone: (v: string | null) => void }) {
    return <input autoFocus aria-label="Folder name" defaultValue={initial} className="min-w-0 flex-1 rounded bg-muted px-1.5 py-0.5 text-sm outline-none ring-1 ring-primary"
      onBlur={(e) => onDone(e.target.value.trim() || null)} onKeyDown={(e) => { if (e.key === 'Enter') (e.target as HTMLInputElement).blur(); if (e.key === 'Escape') onDone(null) }} />
  }

  function renderFolder(f: Folder, depth: number) {
    const isOpen = open.has(f.id)
    const children = kids.get(f.id) ?? []
    const files = docs.filter((d) => d.folder_id === f.id)
    return (
      <li key={f.id}>
        <div
          draggable onDragStart={(e) => e.dataTransfer.setData(DRAG, `folder:${f.id}`)} {...dropProps(f.id)}
          className={cn('group flex items-center gap-1 rounded-md py-1 pr-1 text-sm', folder === f.id ? 'bg-primary/20' : 'hover:bg-muted', over === f.id && 'ring-1 ring-accent')}
          style={{ paddingLeft: depth * 14 + 4 }}
        >
          <button aria-label={isOpen ? 'Collapse' : 'Expand'} onClick={() => toggle(f.id)} className="text-muted-foreground">{isOpen ? <ChevronDown className="size-4" /> : <ChevronRight className="size-4" />}</button>
          {editing?.id === f.id ? (
            <NameInput initial={f.name} onDone={(v) => { setEditing(null); if (v && v !== f.name) guard(() => renameFolder(f.id, v)) }} />
          ) : (
            <button className="flex min-w-0 flex-1 items-center gap-1.5 text-left" onClick={() => { onFolder(f.id); setOpen((s) => new Set(s).add(f.id)) }} onDoubleClick={() => setEditing({ id: f.id, parent: f.parent_id })}>
              {isOpen ? <FolderOpen className="size-4 shrink-0 text-accent" /> : <FolderIcon className="size-4 shrink-0 text-accent" />}
              <span className="truncate">{f.name}</span><span className="text-xs text-muted-foreground">{counts(f.id)}</span>
            </button>
          )}
          <span className="hidden gap-1 group-hover:flex">
            <button aria-label={`New subfolder in ${f.name}`} title="New subfolder" onClick={() => { setOpen((s) => new Set(s).add(f.id)); setEditing({ id: 'new', parent: f.id }) }}><FolderPlus className="size-3.5 text-muted-foreground hover:text-foreground" /></button>
            <button aria-label={`Rename ${f.name}`} title="Rename" onClick={() => setEditing({ id: f.id, parent: f.parent_id })}><Pencil className="size-3.5 text-muted-foreground hover:text-foreground" /></button>
            <button aria-label={`Delete folder ${f.name}`} title="Delete folder (files move up)" onClick={() => { if (confirm(`Delete folder "${f.name}" and its subfolders? Files inside move up one level.`)) guard(async () => { await deleteFolder(f.id); if (folder === f.id) onFolder(null) }) }}><Trash2 className="size-3.5 text-muted-foreground hover:text-red-400" /></button>
          </span>
        </div>
        {isOpen && (
          <ul>
            {editing?.id === 'new' && editing.parent === f.id && newRow(depth + 1, f.id)}
            {children.map((c) => renderFolder(c, depth + 1))}
            {files.map((d) => fileRow(d, depth + 1))}
          </ul>
        )}
      </li>
    )
  }

  const newRow = (depth: number, parent: number | null) => (
    <li style={{ paddingLeft: depth * 14 + 22 }} className="py-1">
      <NameInput initial="" onDone={(v) => { setEditing(null); if (v) guard(async () => { await createFolder(v, parent); if (parent != null) setOpen((s) => new Set(s).add(parent)) }) }} />
    </li>
  )

  const fileRow = (d: Doc, depth: number) => (
    <li key={d.id} draggable onDragStart={(e) => e.dataTransfer.setData(DRAG, `doc:${d.id}`)}
      className={cn('group flex items-center gap-2 rounded-md py-1 pr-1 text-sm', selected === d.id ? 'bg-muted' : 'hover:bg-muted')} style={{ paddingLeft: depth * 14 + 22 }}>
      <button className="flex min-w-0 flex-1 items-center gap-2 text-left" onClick={() => onSelect(d.id)} onDoubleClick={() => onView(d.id)} title="Click to select, double-click to preview">
        <FileText className="size-4 shrink-0 text-muted-foreground" /><span className="truncate">{d.name}</span>
      </button>
      <button aria-label={`Preview ${d.name}`} title="Preview" className="opacity-0 group-hover:opacity-100 focus:opacity-100" onClick={() => onView(d.id)}><Eye className="size-4 text-muted-foreground hover:text-foreground" /></button>
      <button aria-label={`Delete ${d.name}`} className="opacity-0 group-hover:opacity-100 focus:opacity-100" onClick={() => guard(() => deleteDoc(d.id))}><Trash2 className="size-4 text-muted-foreground" /></button>
    </li>
  )

  const roots = kids.get(null) ?? []
  const looseFiles = docs.filter((d) => d.folder_id == null)

  return (
    <aside className="glass flex h-full w-full min-w-0 overflow-y-auto flex-col gap-3 border-r border-border p-4">
      <h1 className="text-lg font-semibold"><span className="gradient-text">DocBrain</span></h1>
      <div onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); handle(e.dataTransfer.files) }}
        className="flex flex-col items-center gap-2 rounded-lg border-2 border-dashed border-border p-3 text-center text-xs text-muted-foreground">
        <Upload className="size-5" />
        <p>Drop files here · max {MAX_MB} MB<br />{folder == null ? 'Adding to: All documents' : `Adding to: ${folders.find((f) => f.id === folder)?.name}`}</p>
        <input ref={input} type="file" multiple accept={ACCEPT} hidden onChange={(e) => { if (e.target.files) handle(e.target.files); e.target.value = '' }} />
        <button disabled={busy} onClick={() => input.current?.click()} className="rounded-md border border-border bg-card px-3 py-1 text-sm text-foreground hover:bg-muted disabled:opacity-50">{busy ? 'Reading…' : 'Choose files'}</button>
      </div>
      {errors.map((e) => <p key={e} role="alert" className="text-xs text-red-400">{e}</p>)}

      <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wide text-muted-foreground">
        <span>Workspace</span>
        <button aria-label="New folder" title="New folder" onClick={() => setEditing({ id: 'new', parent: folder })} className="hover:text-foreground"><FolderPlus className="size-4" /></button>
      </div>
      <ul className="flex-1 space-y-0.5 overflow-auto" aria-label="Folders and files">
        <li>
          <button {...dropProps(null)} onClick={() => onFolder(null)}
            className={cn('flex w-full items-center gap-2 rounded-md px-2 py-1 text-sm', folder == null ? 'bg-primary/20' : 'hover:bg-muted', over === 'root' && 'ring-1 ring-accent')}>
            <Layers className="size-4 text-accent" />All documents<span className="ml-auto text-xs text-muted-foreground">{docs.length}</span>
          </button>
        </li>
        {editing?.id === 'new' && editing.parent == null && newRow(0, null)}
        {editing?.id === 'new' && editing.parent != null && !open.has(editing.parent) && newRow(0, editing.parent)}
        {roots.map((f) => renderFolder(f, 0))}
        {looseFiles.map((d) => fileRow(d, 0))}
        {!docs.length && !folders.length && <li className="px-2 text-sm text-muted-foreground">No documents yet.</li>}
      </ul>
    </aside>
  )
}
