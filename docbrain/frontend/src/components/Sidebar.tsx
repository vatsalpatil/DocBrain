import { FileText, Trash2, Upload } from 'lucide-react'
import { useRef, useState } from 'react'
import { ACCEPT, MAX_MB, deleteDoc, upload, type Doc } from '@/api'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

type Props = { docs: Doc[]; selected: number | null; onSelect: (id: number) => void; onChange: () => void }

export function Sidebar({ docs, selected, onSelect, onChange }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [errors, setErrors] = useState<string[]>([])

  async function handle(files: FileList | File[]) {
    setBusy(true)
    setErrors([])
    for (const f of Array.from(files)) {
      try { await upload(f) } catch (e) { setErrors((x) => [...x, `${f.name}: ${(e as Error).message.replace(`${f.name}: `, '')}`]) }
    }
    setBusy(false)
    onChange()
  }

  return (
    <aside className="glass flex w-72 shrink-0 flex-col gap-3 border-r border-border p-4">
      <h1 className="text-lg font-semibold"><span className="gradient-text">DocBrain</span></h1>
      <div
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => { e.preventDefault(); handle(e.dataTransfer.files) }}
        className="flex flex-col items-center gap-2 rounded-lg border-2 border-dashed border-border p-4 text-center text-sm text-muted-foreground"
      >
        <Upload className="size-5" />
        <p>Drop files here<br />PDF, Office, CSV/Excel, JSON, audio, video, images · max {MAX_MB} MB</p>
        <input ref={input} type="file" multiple accept={ACCEPT} hidden onChange={(e) => e.target.files && handle(e.target.files)} />
        <Button size="sm" variant="outline" disabled={busy} onClick={() => input.current?.click()}>{busy ? 'Reading…' : 'Choose files'}</Button>
      </div>
      {errors.map((e) => <p key={e} role="alert" className="text-xs text-red-400">{e}</p>)}
      <ul className="flex-1 space-y-1 overflow-auto">
        {docs.map((d) => (
          <li key={d.id} className={cn('group flex items-center gap-2 rounded-md px-2 py-1.5 text-sm', selected === d.id ? 'bg-muted' : 'hover:bg-muted')}>
            <button className="flex min-w-0 flex-1 items-center gap-2 text-left" onClick={() => onSelect(d.id)}>
              <FileText className="size-4 shrink-0 text-muted-foreground" />
              <span className="truncate">{d.name}</span>
            </button>
            <button aria-label={`Delete ${d.name}`} className="opacity-0 group-hover:opacity-100 focus:opacity-100"
              onClick={async () => { await deleteDoc(d.id); onChange() }}><Trash2 className="size-4 text-muted-foreground" /></button>
          </li>
        ))}
        {!docs.length && <li className="text-sm text-muted-foreground">No documents yet.</li>}
      </ul>
    </aside>
  )
}
