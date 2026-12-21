import { DEFAULT_FORMATS, isDownloadOnly, wantedFormats } from '@/lib/exportIntent'
import { parseCommand, runCommand } from '@/lib/organize'
import { ScopePicker } from '@/components/ScopePicker'
import { ArrowUp, Check, Copy, Globe, FileText, Loader2, Mic, Paperclip, Sparkles, Square, Undo2, User, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { ExportBar, Rich } from '@/components/Rich'
import { Thinking } from '@/components/Thinking'
import { deleteDoc } from '@/api'
import { ACCEPT, askStream, type Doc, type Folder, type Scope } from '@/api'
import { useDictation } from '@/lib/useDictation'
import { DICT_LANGS } from '@/components/DictationLang'
import { DictationLang } from '@/components/DictationLang'
import { ListenButton } from '@/components/ListenButton'
import { Waveform } from '@/components/Waveform'
import type { Msg } from '@/lib/chats'
import { cn } from '@/lib/utils'
import { confirmAction } from '@/lib/confirm'

const STARTERS = ['Summarize my documents', 'What are the key numbers or dates?', 'List action items as a table I can download', 'Draw a flow diagram of the main process']

type Props = { initial: Msg[]; onSave: (m: Msg[]) => void; hasDocs: boolean; recent: number[]; docs: Doc[]; folders: Folder[]; scope: Scope; onScope: (s: Scope) => void; pending: string | null; onPendingUsed: () => void; onFiles: (f: FileList | File[]) => Promise<number[]> | void }

/** Copies text (with a fallback for pages where the clipboard API is unavailable) and shows a tick for a moment. */
function CopyButton({ text, label, className }: { text: string; label: string; className?: string }) {
  const [done, setDone] = useState(false)
  async function copy() {
    try { await navigator.clipboard.writeText(text) } catch {
      const t = document.createElement('textarea'); t.value = text; t.style.position = 'fixed'; t.style.opacity = '0'
      document.body.append(t); t.select(); document.execCommand('copy'); t.remove()
    }
    setDone(true); window.setTimeout(() => setDone(false), 1500)
  }
  return (
    <button type="button" aria-label={done ? 'Copied' : label} title={done ? 'Copied' : label} onClick={copy} className={cn('grid size-7 shrink-0 place-items-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground', className)}>
      {done ? <Check className="size-3.5 text-green-400" /> : <Copy className="size-3.5" />}
    </button>
  )
}

export function Chat({ initial, onSave, hasDocs, recent, docs, folders, scope, onScope, pending, onPendingUsed, onFiles }: Props) {
  const [msgs, setMsgs] = useState<Msg[]>(initial)
  const [q, setQ] = useState('')
  const [web, setWeb] = useState(() => localStorage.getItem('docbrain.web') === '1') // search the web as well as your files
  const [busy, setBusy] = useState(false)
  const end = useRef<HTMLDivElement>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const baseRef = useRef('')
  const [dictLang, setDictLang] = useState(() => localStorage.getItem('docbrain.dictLang') || 'auto')
  useEffect(() => { localStorage.setItem('docbrain.dictLang', dictLang) }, [dictLang])
  const dict = useDictation((t) => setQ(`${baseRef.current}${baseRef.current && t ? ' ' : ''}${t}`), dictLang)
  const area = useRef<HTMLTextAreaElement>(null)
  useEffect(() => {      // the accurate reading arrived: if the box still holds the draft, it is swapped in (otherwise the person edited it and gets a button instead)
    const r = dict.refined; if (!r) return
    if (q.includes(r.draft)) { setQ(q.replace(r.draft, r.better)); dict.clearRefined() }
  }, [dict.refined]) // eslint-disable-line react-hooks/exhaustive-deps
  const abort = useRef<AbortController | null>(null)
  const msgsRef = useRef<Msg[]>([])
  msgsRef.current = msgs
  const saveRef = useRef(onSave)
  saveRef.current = onSave
  const dirty = useRef(false) // only chats you actually typed in are saved (opening one must not reorder the list)
  useEffect(() => { if (dirty.current && !busy) saveRef.current(msgs) }, [msgs, busy])
  useEffect(() => () => { abort.current?.abort(); if (dirty.current) saveRef.current(msgsRef.current) }, [])

  useEffect(() => { end.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' }) }, [msgs])
  useEffect(() => { if (pending) { onPendingUsed(); void send(pending) } }, [pending]) // eslint-disable-line react-hooks/exhaustive-deps

  function cancelMic() { dict.cancel(); setQ(baseRef.current) } // discard what was dictated, keep what was typed before

  function toggleMic() {
    if (dict.active) { void dict.stop(); return }
    baseRef.current = q.trim()
    void dict.start()
  }

  const patchLast = (f: (m: Msg) => Msg) => setMsgs((m) => [...m.slice(0, -1), f(m[m.length - 1])])

  type Att = { key: number; name: string; thumb?: string; id?: number; state: 'uploading' | 'ok' | 'failed' }
  const [atts, setAtts] = useState<Att[]>([])
  // an empty box (or one line of text) stays a single line; once the text needs more, the box grows with it and keeps about one spare line below the text (up to about 12 lines, then it scrolls); files or pictures give it extra room
  useEffect(() => {
    const a = area.current; if (!a) return
    a.style.height = 'auto'
    const sh = a.scrollHeight
    a.style.height = `${sh <= 40 && !atts.length ? 36 : Math.min(Math.max(sh + 20, atts.length ? 108 : 76), 260)}px`
  }, [q, atts.length])
  /** Attach: show each file as a chip in the box right away (image thumbnail or file icon), upload in the background. */
  async function attach(files: FileList | File[]) {
    const list = Array.from(files)
    const fresh: Att[] = list.map((f, i) => ({ key: Date.now() + i + Math.random(), name: f.name, thumb: f.type.startsWith('image/') ? URL.createObjectURL(f) : undefined, state: 'uploading' }))
    setAtts((a) => [...a, ...fresh])
    const ids = (await onFiles(list)) ?? []
    setAtts((a) => a.map((x) => { const i = fresh.findIndex((f) => f.key === x.key); return i < 0 ? x : { ...x, id: ids[i] > 0 ? ids[i] : undefined, state: ids[i] > 0 ? 'ok' : 'failed' } }))
  }
  const attachRef = useRef(attach); attachRef.current = attach
  useEffect(() => { // files dropped anywhere on the page while in chat
    const h = (e: Event) => { const f = (e as CustomEvent<File[]>).detail; if (f?.length) void attachRef.current(f) }
    window.addEventListener('chat-attach', h); return () => window.removeEventListener('chat-attach', h)
  }, [])
  function unattach(a: Att) {
    if (a.thumb) URL.revokeObjectURL(a.thumb)
    setAtts((x) => x.filter((y) => y.key !== a.key))
    if (a.id) void deleteDoc(a.id).then(() => window.dispatchEvent(new Event('docs-changed'))).catch(() => {}) // removing the chip also removes the upload
  }
  const hist = useRef(-1) // position while stepping back through earlier messages (-1 = not browsing)
  /** Rewind the conversation to just before this message (it and everything after are removed) and put its text back in the box to edit or resend. */
  async function revert(i: number) {
    if (!(await confirmAction({ title: 'Revert the chat to here?', message: 'This message and every reply after it are removed. The text goes back in the box so you can edit it.', confirmLabel: 'Revert' }))) return
    if (busy) abort.current?.abort()
    const text = msgs[i].text
    setMsgs((m) => m.slice(0, i)); dirty.current = true; hist.current = -1
    setQ(text); requestAnimationFrame(() => { const t = document.querySelector<HTMLTextAreaElement>('form textarea'); t?.focus(); t?.setSelectionRange(text.length, text.length) })
  }
  async function send(text: string) {
    const question = text.trim()
    if (!question || busy) return
    dict.cancel(); hist.current = -1
    const attachedIds = atts.flatMap((a) => (a.id ? [a.id] : [])) // a message with attachments is about those files, not the whole library
    const sentAtts = atts; setAtts([]); sentAtts.forEach((a) => a.thumb && setTimeout(() => URL.revokeObjectURL(a.thumb!), 60000))
    const cmd = parseCommand(question, folders)
    if (cmd) { // organising files: done locally, no AI call, no tokens
      setQ(''); dirty.current = true
      setMsgs((m) => [...m, { role: 'user', text: question, files: atts.filter((a) => a.state === 'ok').map((a) => a.name) }, { role: 'assistant', text: 'Working on it…' }])
      try { const reply = await runCommand(cmd, question, recent, scope.docs); patchLast((m) => ({ ...m, text: reply })) }
      catch (err) { patchLast((m) => ({ ...m, text: `Could not do that: ${(err as Error).message}`, error: true })) }
      return
    }
    const prev = [...msgsRef.current].reverse().find((m) => m.role === 'assistant' && m.text && !m.error)
    if (prev && isDownloadOnly(question) && (wantedFormats(question) || /\b(?:download|export)\b/i.test(question))) { // just a download request: reuse the last answer, no AI call
      setQ(''); dirty.current = true
      setMsgs((m) => [...m, { role: 'user', text: question, files: atts.filter((a) => a.state === 'ok').map((a) => a.name) }, { role: 'assistant', text: 'Here is the last answer as a file. Pick a format, or tap "Need another format?" for more.', exportOf: prev.text, exportFormats: wantedFormats(question) ?? DEFAULT_FORMATS }])
      return
    }
    const history = msgsRef.current.filter((m) => !m.error).map((m) => ({ role: m.role, content: m.text }))
    setQ(''); setBusy(true); dirty.current = true
    setMsgs((m) => [...m, { role: 'user', text: question, files: atts.filter((a) => a.state === 'ok').map((a) => a.name) }, { role: 'assistant', text: '' }])
    const ctl = (abort.current = new AbortController())
    // Pacing: each step of the thinking appears about every 900 ms, then the answer types out at a calm, readable speed
    // (a fixed 4 characters every 40 ms (about 100 a second) however fast the model produces text, with a small cushion so it never stops and starts).
    let queue = ''
    const stepQ: { title: string; detail?: string }[] = []
    let stepAt = 0, flow = false, streamDone = false
    const t0 = Date.now()
    const timer = window.setInterval(() => {
      const now = Date.now()
      if (stepQ.length && now - stepAt >= 900) { const st = stepQ.shift()!; stepAt = now; patchLast((m) => ({ ...m, steps: [...(m.steps ?? []), st] })); return }
      if (stepQ.length || !queue) return
      if (!streamDone && queue.length < 60) return // keep a small cushion so a slow model never makes the typing stop and start
      if (!flow) { if (now - stepAt < 900) return; flow = true; patchLast((m) => ({ ...m, thoughtMs: now - t0 })) } // brief pause after the last step
      const n = Math.min(queue.length, queue.length > 1500 ? 7 : 4)
      const piece = queue.slice(0, n); queue = queue.slice(n)
      patchLast((m) => ({ ...m, text: m.text + piece }))
    }, 40)
    try {
      await askStream(question, history, (e) => {
        if (e.type === 'sources') patchLast((m) => ({ ...m, sources: e.sources }))
        else if (e.type === 'step') stepQ.push({ title: e.title, detail: e.detail })
        else if (e.type === 'token') queue += e.text
        else if (e.type === 'done') { patchLast((m) => ({ ...m, sources: e.cited ?? m.sources, model: e.model, reason: e.reason, key: e.key, tokens: e.tokens, switched: e.switched, skipped: e.skipped, images: e.images, web: e.web, at: Date.now() })); window.dispatchEvent(new Event('usage-changed')) }
        else { patchLast((m) => ({ ...m, text: m.text || e.message, error: true })); window.dispatchEvent(new Event('usage-changed')) }
      }, ctl.signal, attachedIds.length ? { folders: [], docs: attachedIds } : scope)
      streamDone = true
    } catch (err) {
      if ((err as Error).name === 'AbortError') { queue = ''; stepQ.length = 0 }
      else patchLast((m) => ({ ...m, text: (err as Error).message, error: true }))
    }
    streamDone = true
    while ((queue || stepQ.length) && !ctl.signal.aborted) await new Promise((r) => setTimeout(r, 24)) // let the reveal finish
    window.clearInterval(timer)
    setBusy(false)
  }

  return (
    <div className="flex h-full w-full flex-col">
      <div className="flex-1 overflow-auto px-3 [scrollbar-gutter:stable] sm:px-6" aria-live="polite">
       <div className="mx-auto max-w-3xl space-y-6 py-4">
        {!msgs.length && (
          <div className="flex flex-col items-center gap-4 pt-16 text-center">
            <div className="grid size-12 place-items-center rounded-2xl bg-gradient-to-br from-primary to-accent"><Sparkles className="size-6 text-white" /></div>
            <h2 className="text-2xl font-semibold"><span className="gradient-text">Ask your data anything</span></h2>
            <p className="max-w-md text-sm text-muted-foreground">{hasDocs ? 'Answers are grounded in your uploaded files, with sources.' : 'Add a file in the Data sources tab (or attach one here), then ask questions about it.'}</p>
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
            <div key={i} className="group flex items-start justify-end gap-2">
              <button type="button" onClick={() => revert(i)} aria-label="Revert chat to here" title="Revert chat to here: removes this message and the replies after it, and puts it back in the box" className="mt-2 grid size-7 place-items-center rounded-md text-muted-foreground opacity-0 transition hover:bg-muted hover:text-foreground focus:opacity-100 group-hover:opacity-100 [@media(hover:none)]:opacity-100"><Undo2 className="size-3.5" /></button>
              <CopyButton text={m.text} label="Copy your message" className="mt-2 opacity-0 transition focus:opacity-100 group-hover:opacity-100 [@media(hover:none)]:opacity-100" />
              <div className="max-w-[80%] rounded-2xl rounded-tr-sm bg-primary px-4 py-2.5 text-sm text-primary-foreground">
                {!!m.files?.length && <div className="mb-1.5 flex flex-wrap gap-1.5">{m.files.map((f) => <span key={f} className="inline-flex max-w-full items-center gap-1 rounded-full bg-black/20 px-2 py-0.5 text-xs"><FileText className="size-3 shrink-0" /><span className="truncate">{f}</span></span>)}</div>}
                <div className="whitespace-pre-wrap">{m.text}</div>
              </div>
              <div className="grid size-8 shrink-0 place-items-center rounded-full bg-muted"><User className="size-4" /></div>
            </div>
          ) : (
            <div key={i} className="flex gap-3">
              <div className="grid size-8 shrink-0 place-items-center rounded-full bg-gradient-to-br from-primary to-accent"><Sparkles className="size-4 text-white" /></div>
              <div className="min-w-0 flex-1 space-y-2">
                <div className={cn('md text-sm leading-relaxed', m.error && 'text-red-400', busy && last && 'cursor')}>
                  <Thinking steps={m.steps ?? []} live={busy && last && !m.text} ms={m.thoughtMs} />
                  {m.text ? <Rich>{m.text}</Rich> : null}
                </div>
                {!!m.web?.length && !(busy && last) && <div className="flex flex-wrap items-center gap-1.5 text-xs"><Globe className="size-3.5 text-muted-foreground" />{m.web.map((w) => <a key={w.url} href={w.url} target="_blank" rel="noreferrer noopener" title={w.title} className="max-w-[16rem] truncate rounded-full border border-border bg-muted px-2.5 py-1 text-foreground hover:border-primary">{w.name} ↗</a>)}</div>}
                {!!m.text && !m.error && !(busy && last) && (() => { if (m.exportOf) return <ExportBar content={m.exportOf} formats={m.exportFormats ?? DEFAULT_FORMATS} />; const f = wantedFormats(msgs[i - 1]?.text ?? ''); return f ? <ExportBar content={m.text} formats={f} /> : null })()}
                {!!m.text && !(busy && last) && (
                  <div className="flex flex-wrap items-center gap-3">
                    <CopyButton text={m.text} label="Copy answer" />
                    {!m.error && <ListenButton text={m.text} />}
                    {(!!m.at || !!m.tokens) && <span className="text-xs text-muted-foreground">{m.at ? new Date(m.at).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) : ''}{m.at && m.tokens ? ' \u00b7 ' : ''}{m.tokens ? `${m.tokens.toLocaleString()} tokens` : ''}</span>}
                  </div>
                )}
              </div>
            </div>
          )
        })}
        <div ref={end} />
       </div>
      </div>
      <div className="mx-auto w-full max-w-3xl pb-3 pl-3 pr-[calc(0.75rem+10px)] sm:pb-6 sm:pl-6 sm:pr-[calc(1.5rem+10px)]">
      <ScopePicker docs={docs} folders={folders} scope={scope} onChange={onScope} />
      {dict.error && <p role="alert" className="mb-1 text-xs text-red-400">{dict.error}</p>}
      {dict.refined && !dict.active && (
        <p className="mb-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground" role="status">
          <span>A more accurate reading of your voice is ready.</span>
          <button type="button" onClick={() => { setQ(`${baseRef.current}${baseRef.current ? ' ' : ''}${dict.refined!.better}`); dict.clearRefined() }} className="rounded-full border border-primary/60 px-2 py-0.5 text-primary hover:bg-primary/10">Use it</button>
        </p>
      )}
      {dict.heard && !dict.active && q.trim() && (
        <p className="mb-1 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground" role="status">
          <span>Heard as <b className="text-foreground">{DICT_LANGS.find((l) => l.id === dict.heard)?.sub ?? dict.heard}</b>. Not right? Understand it again as</span>
          {DICT_LANGS.filter((l) => l.id !== 'auto' && l.id !== dict.heard).map((l) => <button key={l.id} type="button" disabled={dict.busy} onClick={() => void dict.retry(l.id)} className="rounded-full border border-border px-2 py-0.5 text-foreground hover:border-primary hover:text-primary disabled:opacity-50" lang={l.id === 'en' ? undefined : l.id}>{l.label}</button>)}
          {(dict.busy || dict.refining) && <span className="inline-flex items-center gap-1"><Loader2 className="size-3 animate-spin" />{dict.refining && !dict.busy ? 'checking with the accurate model…' : ''}</span>}
        </p>
      )}
      <form onSubmit={(e) => { e.preventDefault(); void send(q) }} className={cn('glass mb-2 flex flex-wrap items-end gap-2 rounded-2xl border p-2 transition focus-within:border-primary', dict.active ? 'border-primary shadow-[0_0_0_3px_color-mix(in_srgb,var(--color-primary)_25%,transparent)]' : 'border-border')}>
        {!!atts.length && (
          <div className="flex w-full flex-wrap gap-3 px-1 pb-1 pt-2">
            {atts.map((a) => (
              <div key={a.key} title={a.name} className={cn('group/att relative flex items-center gap-2 overflow-hidden rounded-xl border bg-muted/60 text-xs', a.thumb ? 'size-28 justify-center rounded-2xl' : 'min-h-14 max-w-[16rem] py-2.5 pl-3 pr-8 text-sm', a.state === 'failed' ? 'border-red-400/70' : 'border-border')}>
                {a.thumb ? <img src={a.thumb} alt={a.name} className="size-full object-cover" /> : <><FileText className="size-5 shrink-0 text-accent" /><span className="line-clamp-2 break-all">{a.name}</span></>}
                {a.state === 'uploading' && <span className="absolute inset-0 grid place-items-center bg-black/40"><Loader2 className="size-4 animate-spin text-white" /></span>}
                {a.state === 'failed' && <span className="absolute inset-x-0 bottom-0 bg-red-500/80 text-center text-[10px] text-white">failed</span>}
                <button type="button" aria-label={`Remove ${a.name}`} onClick={() => unattach(a)} className="absolute right-1 top-1 grid size-5 place-items-center rounded-full bg-black/60 text-white opacity-90 hover:bg-black"><X className="size-3" /></button>
              </div>
            ))}
          </div>
        )}
        <input ref={fileInput} type="file" multiple hidden accept={ACCEPT} onChange={(e) => { if (e.target.files) void attach(e.target.files); e.target.value = '' }} />
        {!dict.active && <button type="button" aria-label="Search the web too" aria-pressed={web} title={web ? 'Web search is on: answers also use the internet' : 'Turn on web search (or just say "search the web")'} onClick={() => setWeb((w) => { localStorage.setItem('docbrain.web', w ? '0' : '1'); return !w })} className={cn('grid size-9 place-items-center rounded-xl hover:bg-muted', web ? 'bg-primary/15 text-primary' : 'text-muted-foreground hover:text-foreground')}><Globe className="size-5" /></button>}
        {!dict.active && <button type="button" aria-label="Attach files" onClick={() => fileInput.current?.click()} className="grid size-9 place-items-center rounded-xl text-muted-foreground hover:bg-muted hover:text-foreground"><Paperclip className="size-4" /></button>}
        <textarea
          ref={area} aria-label="Question" rows={1} value={q} placeholder={dict.phase === 'finishing' ? 'Your text will appear here…' : dict.active ? 'Listening… speak, then press the tick' : 'Ask about your data…'}
          onChange={(e) => setQ(e.target.value)}
          onPaste={(e) => { if (e.clipboardData.files.length) { e.preventDefault(); void attach(e.clipboardData.files) } }}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); void send(q) }
            else if ((e.key === 'ArrowUp' || e.key === 'ArrowDown') && !e.altKey && !e.ctrlKey && !e.metaKey && !e.shiftKey) { // like a terminal / Claude: step through your earlier messages
              const sent = msgs.filter((m) => m.role === 'user').map((m) => m.text)
              const el = e.currentTarget
              if (!sent.length || (hist.current < 0 && q.trim())) return
              if (hist.current >= 0 && q !== sent[sent.length - 1 - hist.current]) { hist.current = -1; return } // edited: leave the arrows alone
              if (e.key === 'ArrowUp' && hist.current < 0 && el.selectionStart !== 0 && q) return
              e.preventDefault()
              const next = e.key === 'ArrowUp' ? Math.min(hist.current + 1, sent.length - 1) : hist.current - 1
              if (e.key === 'ArrowDown' && hist.current < 0) return
              hist.current = next; setQ(next < 0 ? '' : sent[sent.length - 1 - next])
              requestAnimationFrame(() => el.setSelectionRange(el.value.length, el.value.length))
            }
          }}
          className={cn('max-h-[260px] min-h-9 resize-none bg-transparent px-2 py-1.5 text-sm leading-5 outline-none placeholder:text-muted-foreground', dict.active ? 'basis-full' : 'flex-1')}
        />
        {dict.active ? (
          <div className="flex basis-full items-center gap-2" role="group" aria-label="Voice dictation">
            <button type="button" aria-label="Cancel dictation" title="Cancel" onClick={cancelMic} className="grid size-9 shrink-0 place-items-center rounded-full border border-border text-muted-foreground hover:bg-muted hover:text-foreground"><X className="size-4" /></button>
            {dict.phase === 'finishing' ? (
              <div role="status" aria-live="polite" className="flex h-9 min-w-0 flex-1 items-center gap-3 rounded-full bg-primary/10 px-4 ring-1 ring-primary/30">
                <Loader2 className="size-4 shrink-0 animate-spin text-primary" aria-hidden="true" />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-xs font-medium text-primary">{dict.eta.left > 0.5 ? `Converting your voice to text… about ${Math.ceil(dict.eta.left)}s left` : 'Almost done…'}</span>
                  <span className="relative mt-1 block h-1 overflow-hidden rounded-full bg-primary/20" aria-hidden="true">{dict.eta.left > 0.5 ? <span className="absolute inset-y-0 left-0 rounded-full bg-primary transition-[width] duration-200" style={{ width: `${Math.round(dict.eta.pct * 100)}%` }} /> : <span className="absolute inset-y-0 w-1/4 rounded-full bg-primary" style={{ animation: 'pipemove 1.3s ease-in-out infinite' }} />}</span>
                </span>
              </div>
            ) : (
              <div role="status" aria-live="polite" className="flex h-9 min-w-0 flex-1 items-center gap-3 rounded-full bg-muted/60 px-4">
                <Waveform analyser={dict.analyser} bars={36} className="h-6 min-w-0 flex-1" />
                <span className="shrink-0 text-xs tabular-nums text-muted-foreground">{`${Math.floor(dict.seconds / 60)}:${String(dict.seconds % 60).padStart(2, '0')}`}</span>
              </div>
            )}
            <button type="button" aria-label={dict.phase === 'finishing' ? 'Skip waiting' : 'Stop dictation'} title={dict.phase === 'finishing' ? 'Converting…' : 'Done: convert my voice to text'} disabled={dict.phase === 'finishing'} onClick={toggleMic} className="grid size-9 shrink-0 place-items-center rounded-full bg-primary text-primary-foreground">
              {dict.phase === 'finishing' ? <Loader2 className="size-4 animate-spin" /> : <Check className="size-4" />}
            </button>
          </div>
        ) : (
          <>
            <DictationLang value={dictLang} onChange={setDictLang} />
            <button type="button" aria-label="Dictate with your voice" disabled={busy} onClick={toggleMic} className="grid size-9 place-items-center rounded-xl text-muted-foreground hover:bg-muted hover:text-foreground"><Mic className="size-4" /></button>
            {busy ? (
              <button type="button" aria-label="Stop" onClick={() => abort.current?.abort()} className="grid size-9 place-items-center rounded-xl bg-muted hover:bg-border"><Square className="size-4" /></button>
            ) : (
              <button type="submit" aria-label="Send" disabled={!q.trim()} className="grid size-9 place-items-center rounded-xl bg-primary text-white disabled:opacity-40"><ArrowUp className="size-4" /></button>
            )}
          </>
        )}
      </form>
      </div>
    </div>
  )
}
