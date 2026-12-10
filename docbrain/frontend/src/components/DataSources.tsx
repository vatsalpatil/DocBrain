import { Eye, FileText, MessageSquare, Search, Trash2, Upload } from 'lucide-react'
import { useMemo, useRef, useState } from 'react'
import { ACCEPT, MAX_MB, deleteDoc, type Doc, type Folder } from '@/api'
import { DataTree } from '@/components/DataTree'
import { cn } from '@/lib/utils'
import { confirmAction } from '@/lib/confirm'

export const CHAT_FOLDER = 'Chat uploads'

type Props = {
  docs: Doc[]; folders: Folder[]; folder: number | null; selected: number | null
  onFolder: (id: number | null) => void; onSelect: (id: number) => void; onView: (id: number) => void
  onChange: () => void; onFiles: (f: FileList | File[]) => void; onAsk: (q: string) => void
}

const when = (t: number) => { const d = new Date(t < 1e12 ? t * 1000 : t); return isNaN(+d) ? '' : d.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) }

export function DataSources({ docs, folders, folder, selected, onFolder, onSelect, onView, onChange, onFiles, onAsk }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const [q, setQ] = useState('')
  const [over, setOver] = useState(false)
  const [err, setErr] = useState('')

  const byId = useMemo(() => new Map(folders.map((f) => [f.id, f])), [folders])
  const path = (id: number | null): string => { const out: string[] = []; for (let f = id == null ? undefined : byId.get(id); f; f = f.parent_id == null ? undefined : byId.get(f.parent_id)) out.unshift(f.name); return out.join(' / ') || 'No folder' }
  const inScope = useMemo(() => {
    if (folder == null) return null
    const ids = new Set<number>([folder]); let grew = true
    while (grew) { grew = false; for (const f of folders) if (f.parent_id != null && ids.has(f.parent_id) && !ids.has(f.id)) { ids.add(f.id); grew = true } }
    return ids
  }, [folder, folders])
  const rows = docs.filter((d) => (!inScope || (d.folder_id != null && inScope.has(d.folder_id))) && (!q || d.name.toLowerCase().includes(q.toLowerCase()) || d.kind.includes(q.toLowerCase())))
  const scopeName = folder == null ? 'All documents' : path(folder)
  const chatFolderId = folders.find((f) => f.name === CHAT_FOLDER && f.parent_id == null)?.id

  return (
    <div className="mx-auto flex h-full w-full max-w-6xl flex-col gap-4">
      <div>
        <h1 className="text-2xl font-semibold"><span className="gradient-text">Data sources</span></h1>
        <p className="text-sm text-muted-foreground">Import files, organise them in folders and view them. Files you attach in the chat land in <b className="text-foreground">{CHAT_FOLDER}</b>.</p>
      </div>

      <div onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)} onDrop={(e) => { e.preventDefault(); e.stopPropagation(); setOver(false); onFiles(e.dataTransfer.files) }}
        className={cn('glass flex flex-wrap items-center gap-4 rounded-2xl border-2 border-dashed p-4 transition', over ? 'border-primary bg-primary/10' : 'border-border')}>
        <div className="grid size-11 place-items-center rounded-xl bg-gradient-to-br from-primary to-accent"><Upload className="size-5 text-white" /></div>
        <div className="min-w-0 flex-1">
          <p className="font-medium">Drop files here to import</p>
          <p className="text-xs text-muted-foreground">PDF, Word, PowerPoint, Excel, CSV, JSON, text, images, audio and video · max {MAX_MB} MB each · adding to <b className="text-foreground">{scopeName}</b></p>
          {err && <p role="alert" className="text-xs text-red-400">{err}</p>}
        </div>
        <input ref={input} type="file" multiple hidden accept={ACCEPT} onChange={(e) => { if (e.target.files) onFiles(e.target.files); e.target.value = '' }} />
        <button onClick={() => input.current?.click()} className="rounded-xl bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:opacity-90">Choose files</button>
      </div>

      <div className="grid min-h-0 flex-1 gap-4 lg:grid-cols-[18rem_1fr]">
        <section className="glass min-h-0 overflow-auto rounded-2xl border border-border p-3" aria-label="Folders">
          <DataTree docs={docs} folders={folders} selected={selected} folder={folder} onSelect={onSelect} onView={onView} onFolder={onFolder} onChange={onChange} />
        </section>

        <section className="glass flex min-h-0 flex-col rounded-2xl border border-border" aria-label="Files">
          <div className="flex flex-wrap items-center gap-3 border-b border-border p-3">
            <h2 className="font-semibold">{scopeName}</h2><span className="text-xs text-muted-foreground">{rows.length} file{rows.length === 1 ? '' : 's'}</span>
            <label className="relative ml-auto block"><Search className="pointer-events-none absolute left-2.5 top-2 size-4 text-muted-foreground" />
              <input aria-label="Filter files" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter by name or type" className="h-8 w-52 rounded-lg border border-border bg-background/60 pl-8 pr-2 text-sm outline-none focus:border-primary" /></label>
          </div>
          <div className="min-h-0 flex-1 overflow-auto">
            <table className="w-full text-left text-sm">
              <thead className="sticky top-0 bg-card text-xs uppercase text-muted-foreground"><tr><th className="px-3 py-2">Name</th><th className="px-3 py-2">Type</th><th className="hidden px-3 py-2 md:table-cell">Folder</th><th className="hidden px-3 py-2 sm:table-cell">Characters</th><th className="hidden px-3 py-2 lg:table-cell">Added</th><th className="px-3 py-2 text-right">Actions</th></tr></thead>
              <tbody>
                {rows.map((d) => (
                  <tr key={d.id} onClick={() => onSelect(d.id)} onDoubleClick={() => onView(d.id)} className={cn('cursor-pointer border-t border-border', selected === d.id ? 'bg-primary/10' : 'hover:bg-muted/50')}>
                    <td className="max-w-[16rem] px-3 py-2"><span className="flex items-center gap-2"><FileText className="size-4 shrink-0 text-muted-foreground" /><span className="truncate" title={d.name}>{d.name}</span>
                      {d.folder_id != null && d.folder_id === chatFolderId && <span className="shrink-0 rounded-full bg-accent/15 px-2 text-[10px] text-accent">from chat</span>}</span></td>
                    <td className="px-3 py-2"><span className="rounded-md bg-muted px-1.5 py-0.5 text-xs uppercase">{d.kind}</span></td>
                    <td className="hidden max-w-[12rem] truncate px-3 py-2 text-muted-foreground md:table-cell">{path(d.folder_id)}</td>
                    <td className="hidden px-3 py-2 text-muted-foreground sm:table-cell">{d.chars.toLocaleString()}</td>
                    <td className="hidden px-3 py-2 text-muted-foreground lg:table-cell">{when(d.added)}</td>
                    <td className="px-3 py-2"><span className="flex justify-end gap-1">
                      <button aria-label={`Preview ${d.name}`} title="Preview" onClick={(e) => { e.stopPropagation(); onView(d.id) }} className="grid size-7 place-items-center rounded-md hover:bg-muted"><Eye className="size-4" /></button>
                      <button aria-label={`Ask AI about ${d.name}`} title="Ask AI" onClick={(e) => { e.stopPropagation(); onAsk(`Summarize the file "${d.name}"`) }} className="grid size-7 place-items-center rounded-md hover:bg-muted"><MessageSquare className="size-4" /></button>
                      <button aria-label={`Delete ${d.name}`} title="Delete" onClick={async (e) => { e.stopPropagation(); if (!(await confirmAction({ title: `Delete "${d.name}"?`, message: 'The file and its stored copy are removed. This cannot be undone.' }))) return; try { await deleteDoc(d.id); onChange() } catch (x) { setErr((x as Error).message) } }} className="grid size-7 place-items-center rounded-md text-muted-foreground hover:bg-muted hover:text-red-400"><Trash2 className="size-4" /></button></span></td>
                  </tr>
                ))}
                {!rows.length && <tr><td colSpan={6} className="px-3 py-10 text-center text-muted-foreground">{docs.length ? 'No files match.' : 'No data yet - drop files above to import them.'}</td></tr>}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  )
}
