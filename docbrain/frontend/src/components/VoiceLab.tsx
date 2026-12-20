import { AlertCircle, AudioLines, CheckCircle2, FileAudio, Library, Loader2, Mic, Square, Upload } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { getDocVoice, getVoiceJob, startVoiceJob, warmupVoice, type Doc, type VoiceJob, type VoiceReport as Report } from '@/api'
import { VoiceReport } from '@/components/VoiceReport'
import { Waveform } from '@/components/Waveform'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

const LANGS = [{ id: 'auto', label: 'Auto-detect', sub: 'any language' }, { id: 'en', label: 'English', sub: 'English' }, { id: 'hi', label: 'हिन्दी', sub: 'Hindi' }, { id: 'gu', label: 'ગુજરાતી', sub: 'Gujarati' }, { id: 'mr', label: 'मराठी', sub: 'Marathi' }]
type Level = 'low' | 'medium' | 'high'
const LEVELS: { id: Level; label: string; hint: string; speed: string; rank: number }[] = [
  { id: 'low', label: 'Low', hint: 'Small models. Quickest, may miss words in Gujarati and noisy audio.', speed: 'about half the audio length', rank: 0 },
  { id: 'medium', label: 'Medium', hint: 'Balanced speed and accuracy.', speed: 'about 1 to 2 times the audio length', rank: 1 },
  { id: 'high', label: 'High', hint: 'Largest models. Most accurate, best for real conversations.', speed: 'about 3 times the audio length or more', rank: 2 },
]
const AV = new Set(['mp3', 'wav', 'm4a', 'ogg', 'webm', 'flac', 'aac', 'mp4', 'mov', 'mkv', 'avi'])
/** "20261213_140532" (YYYYMMDD_HHMMSS, local time): the date and time make every recording recognisable in the library. */
const stamp = () => { const d = new Date(), p = (n: number) => String(n).padStart(2, '0'); return `recording_${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}_${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}` }
const mmss = (t: number) => `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(Math.floor(t % 60)).padStart(2, '0')}`

function Step({ n, title, hint, children }: { n: number; title: string; hint?: string; children: React.ReactNode }) {
  return (
    <section aria-labelledby={`vl-step-${n}`}>
      <div className="mb-2.5 flex items-center gap-2.5">
        <span className="grid size-6 shrink-0 place-items-center rounded-full bg-primary/20 text-xs font-bold text-primary" aria-hidden="true">{n}</span>
        <h2 id={`vl-step-${n}`} className="text-sm font-semibold">{title}</h2>
        {hint && <span className="hidden text-xs text-muted-foreground sm:inline">{hint}</span>}
      </div>
      {children}
    </section>
  )
}

/** Speech in, insight out: record or upload a voice in Hindi, Gujarati, English (or any language), then see the transcript in its own script, the English translation,
 *  the tone of voice, emotion and sentiment over time, a summary and action items. */
export function VoiceLab({ docs, onSaved, onAskDoc }: { docs: Doc[]; onSaved: () => void; onAskDoc: (docId: number, q: string) => void }) {
  const [lang, setLang] = useState(() => localStorage.getItem('docbrain.voiceLang') || 'auto')
  const [level, setLevel] = useState<Level>(() => (['low', 'medium', 'high'].includes(localStorage.getItem('docbrain.voiceLevel') || '') ? localStorage.getItem('docbrain.voiceLevel') : 'medium') as Level)
  useEffect(() => { localStorage.setItem('docbrain.voiceLevel', level) }, [level])
  const [translate, setTranslate] = useState(true)
  const [save, setSave] = useState(true)
  const [blob, setBlob] = useState<{ b: Blob; name: string } | null>(null)
  const [docId, setDocId] = useState<number | ''>('')
  const [job, setJob] = useState<({ id: string; since: number } & Partial<VoiceJob> & { progress: number; stage: string }) | null>(null)
  const [pct, setPct] = useState(0)                      // the percentage shown: eases towards the real progress and creeps slowly between updates
  const [now, setNow] = useState(Date.now())
  const [model, setModel] = useState<{ model: string; cached: boolean } | null>(null)
  const [report, setReport] = useState<Report | null>(null)
  const [audioUrl, setAudioUrl] = useState<string | null>(null)
  const [err, setErr] = useState('')
  // recording
  const [rec, setRec] = useState(false)
  const [secs, setSecs] = useState(0)
  const [analyser, setAnalyser] = useState<AnalyserNode | null>(null)
  const mr = useRef<MediaRecorder | null>(null)
  const chunks = useRef<Blob[]>([])
  const stream = useRef<MediaStream | null>(null)
  const ctx = useRef<AudioContext | null>(null)
  const timer = useRef<number>(0)
  const fileIn = useRef<HTMLInputElement>(null)
  const media = docs.filter((d) => AV.has(d.kind))
  useEffect(() => { localStorage.setItem('docbrain.voiceLang', lang) }, [lang])
  useEffect(() => () => { window.clearInterval(timer.current); stream.current?.getTracks().forEach((t) => t.stop()); void ctx.current?.close().catch(() => {}) }, [])

  const stopRec = useCallback(() => { window.clearInterval(timer.current); const r = mr.current; if (r && r.state !== 'inactive') window.setTimeout(() => { if (r.state !== 'inactive') r.stop() }, 400) }, [])        // a moment longer, so the last word is not cut off
  const peak = useRef(0)
  const [mics, setMics] = useState<{ id: string; label: string }[]>([])
  const [micId, setMicId] = useState(() => localStorage.getItem('docbrain.micId') ?? '')
  const [quiet, setQuiet] = useState(false)               // true while nothing audible reaches the microphone
  const listMics = useCallback(async () => {
    try { const d = (await navigator.mediaDevices.enumerateDevices()).filter((x) => x.kind === 'audioinput' && x.deviceId); setMics(d.map((x, i) => ({ id: x.deviceId, label: x.label || `Microphone ${i + 1}` }))) } catch { /* no list: the default microphone is used */ }
  }, [])
  useEffect(() => { void listMics(); navigator.mediaDevices?.addEventListener?.('devicechange', listMics); return () => navigator.mediaDevices?.removeEventListener?.('devicechange', listMics) }, [listMics])
  // warn while recording if the microphone hears nothing (muted, wrong device)
  useEffect(() => {
    if (!rec || !analyser) { setQuiet(false); return }
    const buf = new Uint8Array(analyser.fftSize); let since = performance.now()
    const t = window.setInterval(() => {
      analyser.getByteTimeDomainData(buf)
      let m = 0; for (const v of buf) m = Math.max(m, Math.abs(v - 128))
      if (m > 3) { peak.current = Math.max(peak.current, m); since = performance.now() }
      setQuiet(performance.now() - since > 3000)
    }, 250)
    return () => window.clearInterval(t)
  }, [rec, analyser])

  async function startRec() {
    setErr('')
    if (rec || mr.current?.state === 'recording') return
    if (!navigator.mediaDevices?.getUserMedia) return setErr(window.isSecureContext ? 'This browser cannot record audio. You can upload a recording instead.' : 'Recording needs a secure (https) address. You can upload a recording instead.')
    let s: MediaStream
    try {
      // no automatic volume levelling: it would flatten loud and quiet speech to the same level, and the tone of voice is measured from how loud and lively it is
      const audio: MediaTrackConstraints = { echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 }
      try { s = await navigator.mediaDevices.getUserMedia({ audio: micId ? { ...audio, deviceId: { exact: micId } } : audio }) }
      catch (e) { if (micId && (e as DOMException).name === 'OverconstrainedError') { setMicId(''); s = await navigator.mediaDevices.getUserMedia({ audio }) } else throw e }
    } catch (e) {
      const n = (e as DOMException).name
      return setErr(n === 'NotAllowedError' || n === 'SecurityError' ? 'The browser blocked the microphone. Click the lock icon next to the address, allow Microphone, then try again.'
        : n === 'NotFoundError' ? 'No microphone was found. Plug one in or choose another, then try again.'
        : n === 'NotReadableError' ? 'The microphone is being used by another app. Close it (for example a call or meeting) and try again.'
        : 'The microphone could not start. You can upload a recording instead.')
    }
    void listMics()
    stream.current = s; chunks.current = []; peak.current = 0
    const c = new AudioContext(); ctx.current = c; void c.resume().catch(() => {})
    const an = c.createAnalyser(); an.fftSize = 512; c.createMediaStreamSource(s).connect(an); setAnalyser(an)
    const mime = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus'].find((m) => MediaRecorder.isTypeSupported?.(m))
    const r = new MediaRecorder(s, mime ? { mimeType: mime, audioBitsPerSecond: 128000 } : undefined); mr.current = r
    const t0 = Date.now()
    r.ondataavailable = (e) => e.data.size && chunks.current.push(e.data)
    r.onerror = () => { setErr('The recording stopped because of a microphone error. Please record again.'); window.clearInterval(timer.current) }
    r.onstop = () => {
      s.getTracks().forEach((t) => t.stop()); void c.close().catch(() => {}); setAnalyser(null); setRec(false)
      const b = new Blob(chunks.current, { type: r.mimeType || 'audio/webm' })
      if (Date.now() - t0 < 800 || b.size < 800) return setErr('That recording was too short. Press Start recording, speak for a few seconds, then press Stop.')
      if (peak.current <= 3) setErr('No sound was picked up. Check that the right microphone is selected and not muted, then record again. You can still analyse this recording.')
      setBlob({ b, name: `${stamp()}.${b.type.includes('mp4') ? 'mp4' : b.type.includes('ogg') ? 'ogg' : 'webm'}` }); setDocId('')
    }
    s.getAudioTracks()[0]?.addEventListener('ended', () => { setErr('The microphone was disconnected. What was recorded so far is kept.'); stopRec() })
    r.start(500); setRec(true); setSecs(0); setBlob(null); setReport(null)
    timer.current = window.setInterval(() => setSecs((v) => { if (v + 1 >= 600) stopRec(); return v + 1 }), 1000)
  }

  function pick(files: FileList | null) {
    const f = files?.[0]; if (!f) return
    if (!AV.has(f.name.split('.').pop()?.toLowerCase() ?? '')) return setErr('Please choose an audio or video file (mp3, wav, m4a, webm, mp4...).')
    setErr(''); setBlob({ b: f, name: f.name }); setDocId(''); setReport(null)
  }

  async function analyse(forceLang?: string) {
    setErr(''); setReport(null)
    try {
      const url = docId !== '' ? `/api/documents/${docId}/file` : blob ? URL.createObjectURL(blob.b) : null
      setAudioUrl(url)
      const { job_id } = await startVoiceJob({ file: docId === '' ? blob?.b : undefined, fileName: blob?.name, docId: docId === '' ? undefined : docId, language: forceLang ?? lang, accuracy: level, translate, save })
      setJob({ id: job_id, progress: 0, stage: 'Starting', since: Date.now() }); setPct(0)
    } catch (e) { setErr((e as Error).message) }
  }

  useEffect(() => {
    if (!job) return
    let live = true
    const t = window.setInterval(async () => {
      try {
        const j = await getVoiceJob(job.id)
        if (!live) return
        if (j.status === 'running') setJob((o) => o && { ...o, progress: j.progress, stage: j.stage, partial: j.partial ?? o.partial, model_status: j.model_status, duration: j.duration ?? o.duration, elapsed: j.elapsed })
        else { window.clearInterval(t); setJob(null); if (j.status === 'done' && j.report) { setReport(j.report); if (j.report.doc_id) { setAudioUrl((u) => u ?? `/api/documents/${j.report!.doc_id}/file`); onSaved() } } else setErr(j.error || 'The analysis failed.') }
      } catch (e) { window.clearInterval(t); setJob(null); const m = (e as Error).message; setErr(/unknown or expired/i.test(m) ? 'The server was restarted (an update was installed) while this was running, so the analysis was lost. Press Analyse voice again. If the page looks old, refresh it with Ctrl+Shift+R.' : m) }
    }, 1000)
    return () => { live = false; window.clearInterval(t) }
  }, [job?.id]) // eslint-disable-line react-hooks/exhaustive-deps

  // start loading the speech model as soon as the options are chosen, so Analyse starts at once
  useEffect(() => {
    const t = window.setTimeout(() => { warmupVoice(lang, level).then(setModel).catch(() => {}) }, 350)
    return () => window.clearTimeout(t)
  }, [lang, level])
  useEffect(() => {
    if (!job) { setPct(0); return }
    let raf = 0, last = performance.now()
    const tick = (t: number) => {
      const dt = Math.min(0.1, (t - last) / 1000); last = t
      setPct((p) => {
        const target = (job.progress ?? 0) * 100
        if (p < target) return Math.min(99.4, Math.min(target, p + Math.max(25 * dt, (target - p) * 6 * dt)))
        // while the speech engine works on the first stretch there is nothing to report, so move on a time estimate (about 0.45 s of work per second of audio) up to 30%
        const waiting = /^(Preparing|Loading|Transcribing)/.test(job.stage ?? '') && !job.partial?.length
        if (waiting && p < 30) return p + (26 / Math.max(6, (job.duration ?? 20) * 0.45)) * dt
        return p < target + 4 ? Math.min(99.4, p + 0.9 * dt) : p
      })
      setNow(Date.now()); raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [job?.id, job?.progress]) // eslint-disable-line react-hooks/exhaustive-deps

  const ready = !rec && !job && (blob || docId !== '')
  const chosen = docId !== '' ? media.find((d) => d.id === docId)?.name : blob?.name
  return (
    <div className="mx-auto max-w-5xl space-y-5 pb-28 sm:pb-10">
      <header className="space-y-3">
        <div>
          <h1 className="flex items-center gap-2.5 text-2xl font-bold tracking-tight sm:text-3xl"><span className="grid size-10 place-items-center rounded-xl bg-primary/15"><AudioLines className="size-5 text-accent" /></span><span className="gradient-text">Voice Lab</span></h1>
          <p className="mt-2 max-w-2xl text-sm text-muted-foreground">Turn a voice into words, an English translation, and how it was said: tone, emotion and sentiment over time.</p>
        </div>
        <ul className="flex flex-wrap gap-1.5 text-xs text-muted-foreground" aria-label="What you get">
          {['Transcript in its own script', 'English translation', 'Emotion timeline', 'Summary and action items'].map((t) => <li key={t} className="rounded-full border border-border bg-card/60 px-2.5 py-1">{t}</li>)}
        </ul>
      </header>

      <div className="glass space-y-6 rounded-2xl border border-border p-4 sm:p-6">
        <Step n={1} title="Language spoken" hint="Auto-detect works for most recordings">
          <div className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1 sm:flex-wrap sm:overflow-visible" role="radiogroup" aria-label="Language spoken">
            {LANGS.map((l) => <button key={l.id} type="button" role="radio" aria-checked={lang === l.id} onClick={() => setLang(l.id)} className={cn('shrink-0 rounded-xl border px-4 py-2 text-left transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary', lang === l.id ? 'border-primary bg-primary/15 shadow-[0_0_0_1px_var(--color-primary)]' : 'border-border hover:border-primary/60')}><span className="block text-base font-semibold" lang={l.id === 'auto' ? undefined : l.id}>{l.label}</span><span className="block text-xs text-muted-foreground">{l.sub}</span></button>)}
          </div>
        </Step>

        <Step n={2} title="Add your voice" hint="Record, upload, or reuse a saved one">
          <div className="grid gap-3 md:grid-cols-3">
            <div className={cn('flex flex-col rounded-xl border bg-card/50 p-4 transition', rec ? 'border-red-400/60 bg-red-500/5' : 'border-border')}>
              <p className="mb-3 flex items-center gap-2 text-sm font-medium"><Mic className="size-4 text-accent" />Record now</p>
              {rec ? (
                <div className="mt-auto space-y-3"><div className="flex items-center gap-3"><span className="relative flex size-2.5"><span className="absolute inline-flex size-full animate-ping rounded-full bg-red-400/70" /><span className="relative inline-flex size-2.5 rounded-full bg-red-500" /></span><Waveform analyser={analyser} bars={26} className="h-8 flex-1" /><span className="font-mono text-sm tabular-nums">{mmss(secs)}</span></div>
                  {quiet && <p role="status" className="rounded-lg border border-amber-400/40 bg-amber-400/10 px-2.5 py-1.5 text-xs text-amber-200">I cannot hear anything. Check that your microphone is not muted, or choose another one.</p>}
                  <Button onClick={stopRec} variant="outline" className="w-full gap-2"><Square className="size-4 fill-current" />Stop recording</Button></div>
              ) : <div className="mt-auto space-y-2">
                {mics.length > 1 && <select value={micId} onChange={(e) => { setMicId(e.target.value); localStorage.setItem('docbrain.micId', e.target.value) }} aria-label="Microphone" className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs focus-visible:outline-2 focus-visible:outline-primary"><option value="">Default microphone</option>{mics.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}</select>}
                <Button onClick={startRec} disabled={!!job} className="w-full gap-2"><Mic className="size-4" />Start recording</Button></div>}
            </div>
            <div className="flex flex-col rounded-xl border border-dashed border-border bg-card/50 p-4 transition hover:border-primary/60" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); pick(e.dataTransfer.files) }}>
              <p className="mb-3 flex items-center gap-2 text-sm font-medium"><Upload className="size-4 text-accent" />Upload a file</p>
              <input ref={fileIn} type="file" hidden accept="audio/*,video/*,.mp3,.wav,.m4a,.ogg,.webm,.flac,.aac,.mp4,.mov,.mkv" onChange={(e) => { pick(e.target.files); e.target.value = '' }} />
              <Button variant="outline" onClick={() => fileIn.current?.click()} disabled={rec || !!job} className="mt-auto w-full gap-2"><FileAudio className="size-4" />Choose or drop a file</Button>
            </div>
            <div className="flex flex-col rounded-xl border border-border bg-card/50 p-4">
              <p className="mb-3 flex items-center gap-2 text-sm font-medium"><Library className="size-4 text-accent" />From your library</p>
              <select value={docId} onChange={(e) => { const id = e.target.value ? Number(e.target.value) : ''; setDocId(id); setErr(''); if (id !== '') { setBlob(null); setReport(null); getDocVoice(id).then((r) => { setReport(r); setAudioUrl(`/api/documents/${id}/file`) }).catch(() => {}) } }} disabled={rec || !!job} aria-label="Audio or video already in your library" className="mt-auto w-full rounded-lg border border-border bg-background px-2.5 py-2 text-sm focus-visible:outline-2 focus-visible:outline-primary">
                <option value="">{media.length ? 'Pick a recording…' : 'No audio or video yet'}</option>
                {media.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </div>
          </div>
          {chosen && !rec && (
            <p className="mt-3 flex items-center gap-2 rounded-lg border border-primary/30 bg-primary/10 px-3 py-2 text-sm" role="status"><CheckCircle2 className="size-4 shrink-0 text-primary" /><span className="min-w-0 flex-1 truncate">Ready: <b>{chosen}</b></span>{blob && <span className="shrink-0 text-xs text-muted-foreground">{(blob.b.size / 1e6).toFixed(1)} MB</span>}</p>
          )}
        </Step>

        <Step n={3} title="Accuracy" hint="A bigger model hears more correctly but takes longer">
          <div className="grid gap-2 sm:grid-cols-3" role="radiogroup" aria-label="Accuracy level">
            {LEVELS.map((l) => (
              <button key={l.id} type="button" role="radio" aria-checked={level === l.id} onClick={() => setLevel(l.id)} className={cn('rounded-xl border px-4 py-2.5 text-left transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary', level === l.id ? 'border-primary bg-primary/15 shadow-[0_0_0_1px_var(--color-primary)]' : 'border-border hover:border-primary/60')}>
                <span className="flex items-center justify-between"><span className="font-semibold">{l.label}</span><span className="flex items-center gap-0.5" aria-hidden="true">{[0, 1, 2].map((i) => <i key={i} className={cn('h-3 w-1.5 rounded-sm', i <= l.rank ? 'bg-primary' : 'bg-muted')} />)}</span></span>
                <span className="block text-xs text-muted-foreground">{l.hint}</span>
                <span className="mt-0.5 block text-xs tabular-nums text-accent">{l.speed}</span>
              </button>
            ))}
          </div>
        </Step>

        {model && !job && <p className="text-xs text-muted-foreground">{model.cached ? 'Speech model ready on this server.' : `The first analysis downloads the speech model once (${level === 'high' ? 'about 3 GB' : level === 'medium' ? 'about 1.6 GB' : 'about 0.5 GB'}), then it is instant. It is being prepared now.`}</p>}
        {err && <p role="alert" className="flex items-start gap-2 rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-300"><AlertCircle className="mt-0.5 size-4 shrink-0" />{err}</p>}
      </div>

      <div className="fixed inset-x-0 bottom-0 z-30 flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-border bg-background/95 px-4 py-3 backdrop-blur sm:static sm:z-auto sm:border-0 sm:bg-transparent sm:p-0 sm:backdrop-blur-none">
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="size-4 accent-[var(--color-primary)]" checked={translate} onChange={(e) => setTranslate(e.target.checked)} />Translate to English</label>
        <label className="flex items-center gap-2 text-sm" title="Adds the recording and its transcript to Data sources so you can chat about it"><input type="checkbox" className="size-4 accent-[var(--color-primary)]" checked={save} onChange={(e) => setSave(e.target.checked)} />Save to my library</label>
        <span className="hidden flex-1 sm:block" />
        <Button onClick={() => analyse()} disabled={!ready} className="w-full gap-2 sm:w-auto"><AudioLines className="size-4" />{ready ? 'Analyse voice' : 'Add a voice to start'}</Button>
      </div>
      {job && (() => {
        const secs = Math.max(0, Math.round((now - job.since) / 1000)), p = Math.round(pct)
        const left = pct >= 12 && secs >= 4 ? Math.max(1, Math.round(secs * (100 - pct) / pct)) : null
        const ms = job.model_status, dl = ms?.stage === 'download' && ms.total_mb ? `Downloading the speech model, one time only: ${ms.mb} of ${ms.total_mb} MB` : null
        return (
          <div className="glass rounded-2xl border border-border p-5" role="status" aria-live="polite">
            <div className="flex items-end justify-between gap-4">
              <div className="min-w-0"><p className="flex items-center gap-2 text-sm font-medium"><Loader2 className="size-4 shrink-0 animate-spin text-accent" /><span className="truncate">{dl ?? `${job.stage}…`}</span></p>
                <p className="mt-1 text-xs text-muted-foreground">{secs}s elapsed{left ? ` · about ${left}s left` : ''}{job.duration ? ` · ${Math.round(job.duration)}s of audio` : ''}</p></div>
              <p className="text-4xl font-bold tabular-nums leading-none"><span className="gradient-text">{p}</span><span className="text-xl text-muted-foreground">%</span></p>
            </div>
            <div className="mt-3 h-2.5 overflow-hidden rounded-full bg-muted" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={p}><div className="h-full rounded-full bg-gradient-to-r from-primary to-accent" style={{ width: `${Math.max(2, pct)}%` }} /></div>
            {!!job.partial?.length && (
              <div className="mt-4 rounded-xl border border-border bg-background/40 p-3">
                <p className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Live transcript</p>
                <ul className="max-h-40 space-y-1 overflow-auto text-sm">{job.partial.slice(-8).map((s, i) => <li key={i} className="flex gap-2"><span className="shrink-0 font-mono text-xs text-muted-foreground">{mmss(s.start)}</span><span>{s.text}</span></li>)}</ul>
              </div>
            )}
            <p className="mt-3 text-xs text-muted-foreground">{level === 'high' ? 'High accuracy uses the largest model, so this takes a while. Choose Low or Medium next time for a quicker result.' : level === 'low' ? 'Low accuracy is quickest. Choose High if words are missing.' : 'Medium accuracy balances speed and accuracy.'}</p>
          </div>
        )
      })()}

      {report && <VoiceReport r={report} audioUrl={audioUrl} onAskDoc={onAskDoc} onReanalyse={(l) => { setLang(l); void analyse(l) }} />}
    </div>
  )
}
