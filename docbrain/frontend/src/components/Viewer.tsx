import { Download, ExternalLink, Sparkles, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { fileUrl, preview, type Preview } from '@/api'
import { Rich } from '@/components/Rich'
import { cn } from '@/lib/utils'

export function Viewer({ id, onClose, onAsk }: { id: number; onClose: () => void; onAsk: (q: string) => void }) {
  const [p, setP] = useState<Preview | null>(null)
  const [err, setErr] = useState('')
  const [tab, setTab] = useState<'preview' | 'text'>('preview')

  useEffect(() => { setP(null); setErr(''); setTab('preview'); preview(id).then(setP).catch((e) => setErr(e.message)) }, [id])
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', k)
    return () => window.removeEventListener('keydown', k)
  }, [onClose])

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-black/50" onClick={onClose}>
      <aside role="dialog" aria-modal="true" aria-label={p ? `Preview of ${p.name}` : 'File preview'} onClick={(e) => e.stopPropagation()}
        className="glass flex h-full w-[min(56rem,95vw)] flex-col border-l border-border shadow-2xl">
        <header className="flex items-center gap-2 border-b border-border p-3">
          <div className="min-w-0 flex-1">
            <h2 className="truncate font-semibold">{p?.name ?? 'Loading…'}</h2>
            {p && <p className="text-xs uppercase text-muted-foreground">{p.kind} · {p.text.length.toLocaleString()} characters extracted</p>}
          </div>
          {p && (
            <>
              <button onClick={() => { onAsk(`Summarize the file "${p.name}"`); onClose() }} className="flex items-center gap-1.5 rounded-md bg-primary px-3 py-1.5 text-xs text-white"><Sparkles className="size-3.5" />Ask AI</button>
              {p.has_original && (
                <>
                  <a href={fileUrl(id)} target="_blank" rel="noreferrer" className="flex items-center gap-1.5 rounded-md border border-border px-3 py-1.5 text-xs hover:bg-muted"><ExternalLink className="size-3.5" />Open</a>
                  <a href={fileUrl(id, true)} className="flex items-center gap-1.5 rounded-md border border-border px-3 py-1.5 text-xs hover:bg-muted"><Download className="size-3.5" />Download</a>
                </>
              )}
            </>
          )}
          <button aria-label="Close viewer" onClick={onClose} className="grid size-8 place-items-center rounded-md hover:bg-muted"><X className="size-4" /></button>
        </header>

        <div className="flex gap-1 border-b border-border px-3 pt-2 text-sm">
          {(['preview', 'text'] as const).map((t) => (
            <button key={t} onClick={() => setTab(t)} className={cn('rounded-t-md px-3 py-1.5', tab === t ? 'bg-muted text-foreground' : 'text-muted-foreground hover:text-foreground')}>
              {t === 'preview' ? 'Preview' : 'Extracted text (what the AI reads)'}
            </button>
          ))}
        </div>

        <div className="min-h-0 flex-1 overflow-auto p-4">
          {err && <p role="alert" className="text-sm text-red-400">{err}</p>}
          {!p && !err && <p className="animate-pulse text-sm text-muted-foreground">Loading preview…</p>}
          {p && (tab === 'text'
            ? <pre className="whitespace-pre-wrap text-xs leading-relaxed text-muted-foreground">{p.text || '(no text)'}{p.truncated ? '\n\n… truncated' : ''}</pre>
            : <Body p={p} />)}
        </div>
      </aside>
    </div>
  )
}

function Body({ p }: { p: Preview }) {
  const src = fileUrl(p.id)
  const missing = !p.has_original && ['pdf', 'image', 'audio', 'video'].includes(p.type)
  if (missing) return <Notice>The original file is not stored (it was uploaded before previews existed). Re-upload it to preview it here. Showing the extracted text instead:<pre className="mt-3 whitespace-pre-wrap text-xs">{p.text}</pre></Notice>
  switch (p.type) {
    case 'pdf': return <iframe title={p.name} src={src} className="h-[75vh] w-full rounded-lg border border-border bg-white" />
    case 'image': return <img src={src} alt={p.name} className="mx-auto max-h-[75vh] rounded-lg border border-border object-contain" />
    case 'audio': return <div className="space-y-4"><audio controls src={src} className="w-full" /><Transcript text={p.text} /></div>
    case 'video': return <div className="space-y-4"><video controls src={src} className="mx-auto max-h-[60vh] rounded-lg border border-border" /><Transcript text={p.text} /></div>
    case 'table': return <Sheets sheets={p.sheets ?? []} />
    case 'slides': return <Slides slides={p.slides ?? []} />
    case 'markdown': return <div className="md text-sm leading-relaxed"><Rich>{p.content ?? ''}</Rich></div>
    case 'json': return <JsonView text={p.content ?? ''} />
    default: return <><Note n={p.note} /><pre className="whitespace-pre-wrap text-sm leading-relaxed">{p.content}</pre></>
  }
}

const Note = ({ n }: { n?: string }) => (n ? <p className="mb-2 rounded-md bg-amber-500/10 p-2 text-xs text-amber-300">{n}</p> : null)
const Notice = ({ children }: { children: React.ReactNode }) => <div className="rounded-lg border border-border bg-muted/50 p-4 text-sm text-muted-foreground">{children}</div>
const Transcript = ({ text }: { text: string }) => (
  <div><h3 className="mb-1 text-xs font-medium uppercase text-muted-foreground">Transcript</h3><p className="rounded-lg bg-muted/50 p-3 text-sm leading-relaxed">{text || '(no speech detected)'}</p></div>
)

function Sheets({ sheets }: { sheets: { name: string; rows: string[][] }[] }) {
  const [i, setI] = useState(0)
  const s = sheets[i] ?? sheets[0]
  if (!s) return <Notice>This file has no rows.</Notice>
  const [head, ...body] = s.rows
  return (
    <div className="space-y-2">
      {sheets.length > 1 && (
        <div className="flex flex-wrap gap-1">{sheets.map((x, n) => (
          <button key={x.name} onClick={() => setI(n)} className={cn('rounded-md border px-2.5 py-1 text-xs', n === i ? 'border-primary bg-primary/20' : 'border-border hover:bg-muted')}>{x.name}</button>))}
        </div>
      )}
      <div className="max-h-[68vh] overflow-auto rounded-lg border border-border">
        <table className="w-full border-collapse text-left text-sm">
          <thead className="sticky top-0 bg-card"><tr><th className="w-10 border-b border-border px-2 py-1.5 text-xs text-muted-foreground">#</th>
            {(head ?? []).map((h, c) => <th key={c} className="whitespace-nowrap border-b border-border px-3 py-1.5 font-semibold">{h}</th>)}</tr></thead>
          <tbody>{body.map((r, n) => (
            <tr key={n} className="odd:bg-muted/30"><td className="px-2 py-1 text-xs text-muted-foreground">{n + 1}</td>
              {(head ?? r).map((_, c) => <td key={c} className="whitespace-nowrap px-3 py-1">{r[c] ?? ''}</td>)}</tr>))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-muted-foreground">{body.length} rows{body.length >= 499 ? ' (first 500 shown)' : ''} · {(head ?? []).length} columns</p>
    </div>
  )
}

function Slides({ slides }: { slides: NonNullable<Preview['slides']> }) {
  if (!slides.length) return <Notice>No slides found.</Notice>
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {slides.map((s) => (
        <figure key={s.n} className="flex aspect-video flex-col overflow-hidden rounded-lg border border-border bg-gradient-to-br from-card to-muted p-4">
          <figcaption className="mb-2 flex items-baseline justify-between gap-2"><span className="truncate font-semibold">{s.title}</span><span className="text-xs text-muted-foreground">{s.n}</span></figcaption>
          <ul className="space-y-1 overflow-auto text-sm">{s.text.filter((t) => t !== s.title).map((t, i) => <li key={i} className="flex gap-2"><span className="text-accent">•</span>{t}</li>)}</ul>
          {s.tables.map((t, i) => <table key={i} className="mt-2 w-full text-xs"><tbody>{t.map((r, n) => <tr key={n} className="border-t border-border">{r.map((c, k) => <td key={k} className="px-1 py-0.5">{c}</td>)}</tr>)}</tbody></table>)}
          {s.notes && <p className="mt-auto pt-2 text-xs italic text-muted-foreground">Notes: {s.notes}</p>}
        </figure>
      ))}
    </div>
  )
}

function JsonView({ text }: { text: string }) {
  let pretty = text
  try { pretty = JSON.stringify(JSON.parse(text), null, 2) } catch { /* show as is */ }
  const html = pretty.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/("(?:\\.|[^"\\])*")(\s*:)?|\b(true|false|null)\b|(-?\d+(?:\.\d+)?)/g,
    (m, str, colon, lit, num) => str ? (colon ? `<span style="color:#22d3ee">${str}</span>${colon}` : `<span style="color:#4ade80">${str}</span>`) : lit ? `<span style="color:#c084fc">${lit}</span>` : num ? `<span style="color:#facc15">${num}</span>` : m)
  return <pre className="overflow-auto rounded-lg bg-black/30 p-3 text-sm leading-relaxed" dangerouslySetInnerHTML={{ __html: html }} />
}
