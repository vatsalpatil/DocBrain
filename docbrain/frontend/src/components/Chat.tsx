import { ArrowUp, Copy, Loader2, Mic, Paperclip, Sparkles, Square, User } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { ExportBar, Rich } from '@/components/Rich'
import { ACCEPT, askStream, transcribe } from '@/api'
import { useRecorder } from '@/lib/useRecorder'
import { cn } from '@/lib/utils'

type Msg = { role: 'user' | 'assistant'; text: string; sources?: string[]; model?: string | null; reason?: string | null; key?: string | null; skipped?: number; images?: number; tokens?: number | null; switched?: number; error?: boolean }

const STARTERS = ['Summarize my documents', 'What are the key numbers or dates?', 'List action items as a table I can download', 'Draw a flow diagram of the main process']

type Props = { hasDocs: boolean; folderId: number | null; folderName: string | null; onClearFolder: () => void; pending: string | null; onPendingUsed: () => void; onFiles: (f: FileList | File[]) => void }

export function Chat({ hasDocs, folderId, folderName, onClearFolder, pending, onPendingUsed, onFiles }: Props) {
  const [msgs, setMsgs] = useState<Msg[]>([])
  const [q, setQ] = useState('')
  const [busy, setBusy] = useState(false)
  const end = useRef<HTMLDivElement>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const { recording, seconds, start, stop } = useRecorder()
  const [transcribing, setTranscribing] = useState(false)
  const [micError, setMicError] = useState('')
  const abort = useRef<AbortController | null>(null)
  const msgsRef = useRef<Msg[]>([])
  msgsRef.current = msgs

  useEffect(() => { end.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' }) }, [msgs])
  useEffect(() => { if (pending) { onPendingUsed(); void send(pending) } }, [pending]) // eslint-disable-line react-hooks/exhaustive-deps

  async function toggleMic() {
    setMicError('')
    if (!recording) {
      try { await start() } catch (e) { setMicError((e as Error).message) }
      return
    }
    const blob = await stop()
    if (blob.size < 1000) return setMicError('Nothing was recorded.')
    setTranscribing(true)
    try {
      const { text } = await transcribe(blob)
      if (text) setQ((v) => (v ? v + ' ' : '') + text); else setMicError('No speech detected.')
    } catch (e) { setMicError((e as Error).message) }
    setTranscribing(false)
  }

  const patchLast = (f: (m: Msg) => Msg) => setMsgs((m) => [...m.slice(0, -1), f(m[m.length - 1])])

  async function send(text: string) {
    const question = text.trim()
    if (!question || busy) return
    const history = msgsRef.current.filter((m) => !m.error).map((m) => ({ role: m.role, content: m.text }))
    setQ(''); setBusy(true)
    setMsgs((m) => [...m, { role: 'user', text: question }, { role: 'assistant', text: '' }])
    const ctl = (abort.current = new AbortController())
    try {
      await askStream(question, history, (e) => {
        if (e.type === 'sources') patchLast((m) => ({ ...m, sources: e.sources }))
        else if (e.type === 'token') patchLast((m) => ({ ...m, text: m.text + e.text }))
        else if (e.type === 'done') { patchLast((m) => ({ ...m, model: e.model, reason: e.reason, key: e.key, tokens: e.tokens, switched: e.switched, skipped: e.skipped, images: e.images })); window.dispatchEvent(new Event('usage-changed')) }
        else { patchLast((m) => ({ ...m, text: m.text || e.message, error: true })); window.dispatchEvent(new Event('usage-changed')) }
      }, ctl.signal, folderId)
    } catch (err) {
      if ((err as Error).name !== 'AbortError') patchLast((m) => ({ ...m, text: (err as Error).message, error: true }))
    }
    setBusy(false)
  }

  return (
    <div className="mx-auto flex h-full w-full max-w-3xl flex-col">
      <div className="flex-1 space-y-6 overflow-auto py-4" aria-live="polite">
        {!msgs.length && (
          <div className="flex flex-col items-center gap-4 pt-16 text-center">
            <div className="grid size-12 place-items-center rounded-2xl bg-gradient-to-br from-primary to-accent"><Sparkles className="size-6 text-white" /></div>
            <h2 className="text-2xl font-semibold"><span className="gradient-text">Ask your data anything</span></h2>
            <p className="max-w-md text-sm text-muted-foreground">{hasDocs ? 'Answers are grounded in your uploaded files, with sources.' : 'Upload a file in the sidebar first, then ask questions about it.'}</p>
            {hasDocs && (
              <div className="mt-2 grid w-full gap-2 sm:grid-cols-2">
                {STARTERS.map((s) => (
                  <button key={s} onClick={() => send(s)} className="glass rounded-xl border border-border p-3 text-left text-sm transition hover:border-primary">{s}</button>
                ))}
              </div>
            )}
          </div>
        )}
        {msgs.map((m, i) => {
          const last = i === msgs.length - 1
          return m.role === 'user' ? (
            <div key={i} className="flex justify-end gap-3">
              <div className="max-w-[80%] whitespace-pre-wrap rounded-2xl rounded-tr-sm bg-primary px-4 py-2.5 text-sm text-primary-foreground">{m.text}</div>
              <div className="grid size-8 shrink-0 place-items-center rounded-full bg-muted"><User className="size-4" /></div>
            </div>
          ) : (
            <div key={i} className="flex gap-3">
              <div className="grid size-8 shrink-0 place-items-center rounded-full bg-gradient-to-br from-primary to-accent"><Sparkles className="size-4 text-white" /></div>
              <div className="min-w-0 flex-1 space-y-2">
                <div className={cn('md text-sm leading-relaxed', m.error && 'text-red-400', busy && last && 'cursor')}>
                  {m.text ? <Rich>{m.text}</Rich> : busy && last ? <span className="text-muted-foreground">Searching your documents…</span> : null}
                </div>
                {!!m.sources?.length && (
                  <div className="flex flex-wrap items-center gap-1.5 text-xs">
                    <span className="text-muted-foreground">Sources</span>
                    {m.sources.map((s) => <span key={s} className="rounded-full border border-border bg-muted px-2 py-0.5">{s}</span>)}
                    {m.model && <span className="text-muted-foreground" title={m.reason ?? ''}>· {m.model}{m.reason ? ` (${m.reason})` : ''}{m.skipped ? ` · tried ${m.skipped} other model${m.skipped > 1 ? 's' : ''} first` : ''}{m.images ? ` · ${m.images} image${m.images > 1 ? 's' : ''} sent` : ''}{m.key ? ` · key: ${m.key}` : ''}{m.tokens ? ` · ${m.tokens.toLocaleString()} tokens` : ''}{m.switched ? ` · switched keys ${m.switched}×` : ''}</span>}
                  </div>
                )}
                {!!m.text && !(busy && last) && (
                  <div className="flex flex-wrap items-center gap-3">
                    <button aria-label="Copy answer" onClick={() => navigator.clipboard?.writeText(m.text)} className="text-muted-foreground hover:text-foreground"><Copy className="size-3.5" /></button>
                    {!m.error && <ExportBar content={m.text} />}
                  </div>
                )}
              </div>
            </div>
          )
        })}
        <div ref={end} />
      </div>
      {folderName && (
        <p className="mb-1 flex items-center gap-2 text-xs text-muted-foreground">Searching only in <b className="text-foreground">{folderName}</b>
          <button onClick={onClearFolder} className="rounded-full border border-border px-2 hover:text-foreground">search all documents</button></p>
      )}
      {micError && <p role="alert" className="mb-1 text-xs text-red-400">{micError}</p>}
      {recording && <p role="status" className="mb-1 flex items-center gap-2 text-xs text-red-300"><span className="size-2 animate-pulse rounded-full bg-red-500" />Recording {seconds}s - click the mic again to stop</p>}
      <form onSubmit={(e) => { e.preventDefault(); void send(q) }} className="glass mb-2 flex items-end gap-2 rounded-2xl border border-border p-2 focus-within:border-primary">
        <input ref={fileInput} type="file" multiple hidden accept={ACCEPT} onChange={(e) => { if (e.target.files) onFiles(e.target.files); e.target.value = '' }} />
        <button type="button" aria-label="Attach files" onClick={() => fileInput.current?.click()} className="grid size-9 place-items-center rounded-xl text-muted-foreground hover:bg-muted hover:text-foreground"><Paperclip className="size-4" /></button>
        <textarea
          aria-label="Question" rows={1} value={q} placeholder="Ask about your data…"
          onChange={(e) => setQ(e.target.value)}
          onPaste={(e) => { if (e.clipboardData.files.length) { e.preventDefault(); onFiles(e.clipboardData.files) } }}
          onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); void send(q) } }}
          className="max-h-40 min-h-9 flex-1 resize-none bg-transparent px-2 py-1.5 text-sm outline-none placeholder:text-muted-foreground"
        />
        <button type="button" aria-label={recording ? 'Stop recording' : 'Record voice'} disabled={transcribing || busy} onClick={toggleMic}
          className={cn('grid size-9 place-items-center rounded-xl hover:bg-muted', recording ? 'bg-red-500/20 text-red-400' : 'text-muted-foreground hover:text-foreground')}>
          {transcribing ? <Loader2 className="size-4 animate-spin" /> : recording ? <Square className="size-4" /> : <Mic className="size-4" />}
        </button>
        {busy ? (
          <button type="button" aria-label="Stop" onClick={() => abort.current?.abort()} className="grid size-9 place-items-center rounded-xl bg-muted hover:bg-border"><Square className="size-4" /></button>
        ) : (
          <button type="submit" aria-label="Send" disabled={!q.trim()} className="grid size-9 place-items-center rounded-xl bg-primary text-white disabled:opacity-40"><ArrowUp className="size-4" /></button>
        )}
      </form>
    </div>
  )
}
