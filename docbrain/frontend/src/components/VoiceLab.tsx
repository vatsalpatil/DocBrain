import { AudioLines, FileAudio, Library, Loader2, Mic, Square, Upload } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { getDocVoice, getVoiceJob, startVoiceJob, type Doc, type VoiceReport as Report } from '@/api'
import { VoiceReport } from '@/components/VoiceReport'
import { Waveform } from '@/components/Waveform'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

const LANGS = [{ id: 'auto', label: 'Auto-detect', sub: 'any language' }, { id: 'en', label: 'English', sub: 'English' }, { id: 'hi', label: 'हिन्दी', sub: 'Hindi' }, { id: 'gu', label: 'ગુજરાતી', sub: 'Gujarati' }]
const AV = new Set(['mp3', 'wav', 'm4a', 'ogg', 'webm', 'flac', 'aac', 'mp4', 'mov', 'mkv', 'avi'])
const mmss = (t: number) => `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(Math.floor(t % 60)).padStart(2, '0')}`

/** Speech in, insight out: record or upload a voice in Hindi, Gujarati, English (or any language), then see the transcript in its own script, the English translation,
 *  the tone of voice, emotion and sentiment over time, a summary and action items. */
export function VoiceLab({ docs, onSaved, onAskDoc }: { docs: Doc[]; onSaved: () => void; onAskDoc: (docId: number, q: string) => void }) {
  const [lang, setLang] = useState(() => localStorage.getItem('docbrain.voiceLang') || 'auto')
  const [accurate, setAccurate] = useState(false)
  const [translate, setTranslate] = useState(true)
  const [save, setSave] = useState(true)
  const [blob, setBlob] = useState<{ b: Blob; name: string } | null>(null)
  const [docId, setDocId] = useState<number | ''>('')
  const [job, setJob] = useState<{ id: string; progress: number; stage: string; since: number } | null>(null)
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

  const stopRec = useCallback(() => { window.clearInterval(timer.current); if (mr.current && mr.current.state !== 'inactive') mr.current.stop() }, [])
  async function startRec() {
    setErr('')
    try {
      const s = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
      stream.current = s; chunks.current = []
      const c = new AudioContext(); ctx.current = c; const an = c.createAnalyser(); an.fftSize = 128; c.createMediaStreamSource(s).connect(an); setAnalyser(an)
      const r = new MediaRecorder(s); mr.current = r
      r.ondataavailable = (e) => e.data.size && chunks.current.push(e.data)
      r.onstop = () => {
        s.getTracks().forEach((t) => t.stop()); void c.close().catch(() => {}); setAnalyser(null); setRec(false)
        const b = new Blob(chunks.current, { type: r.mimeType || 'audio/webm' })
        setBlob({ b, name: `recording.${b.type.includes('mp4') ? 'mp4' : b.type.includes('ogg') ? 'ogg' : 'webm'}` }); setDocId('')
      }
      r.start(500); setRec(true); setSecs(0); setBlob(null); setReport(null)
      timer.current = window.setInterval(() => setSecs((v) => { if (v + 1 >= 600) stopRec(); return v + 1 }), 1000)
    } catch { setErr('Microphone unavailable or permission denied. You can upload a recording instead.') }
  }

  function pick(files: FileList | null) {
    const f = files?.[0]; if (!f) return
    if (!AV.has(f.name.split('.').pop()?.toLowerCase() ?? '')) return setErr('Please choose an audio or video file (mp3, wav, m4a, webm, mp4...).')
    setErr(''); setBlob({ b: f, name: f.name }); setDocId(''); setReport(null)
  }

  async function analyse() {
    setErr(''); setReport(null)
    try {
      const url = docId !== '' ? `/api/documents/${docId}/file` : blob ? URL.createObjectURL(blob.b) : null
      setAudioUrl(url)
      const { job_id } = await startVoiceJob({ file: docId === '' ? blob?.b : undefined, fileName: blob?.name, docId: docId === '' ? undefined : docId, language: lang, accuracy: accurate ? 'accurate' : 'fast', translate, save })
      setJob({ id: job_id, progress: 0, stage: 'Starting', since: Date.now() })
    } catch (e) { setErr((e as Error).message) }
  }

  useEffect(() => {
    if (!job) return
    let live = true
    const t = window.setInterval(async () => {
      try {
        const j = await getVoiceJob(job.id)
        if (!live) return
        if (j.status === 'running') setJob((o) => o && { ...o, progress: j.progress, stage: j.stage })
        else { window.clearInterval(t); setJob(null); if (j.status === 'done' && j.report) { setReport(j.report); if (j.report.doc_id) { setAudioUrl((u) => u ?? `/api/documents/${j.report!.doc_id}/file`); onSaved() } } else setErr(j.error || 'The analysis failed.') }
      } catch (e) { window.clearInterval(t); setJob(null); setErr((e as Error).message) }
    }, 1000)
    return () => { live = false; window.clearInterval(t) }
  }, [job?.id]) // eslint-disable-line react-hooks/exhaustive-deps

  const ready = !rec && !job && (blob || docId !== '')
  return (
    <div className="mx-auto max-w-5xl space-y-5 pb-10">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold"><AudioLines className="size-6 text-accent" /><span className="gradient-text">Voice Lab</span></h1>
        <p className="text-sm text-muted-foreground">Record or upload a voice in Hindi, Gujarati, English or any language. You get the words in their own script, an English translation, and how it was said: tone, emotion and sentiment over time.</p>
      </div>

      <div className="glass space-y-4 rounded-2xl border border-border p-5">
        <div>
          <p className="mb-2 text-sm font-medium">Language spoken</p>
          <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="Language spoken">
            {LANGS.map((l) => <button key={l.id} role="radio" aria-checked={lang === l.id} onClick={() => setLang(l.id)} className={cn('rounded-xl border px-4 py-2 text-left transition', lang === l.id ? 'border-primary bg-primary/15' : 'border-border hover:border-primary/60')}><span className="block text-base font-semibold" lang={l.id === 'auto' ? undefined : l.id}>{l.label}</span><span className="block text-xs text-muted-foreground">{l.sub}</span></button>)}
          </div>
        </div>

        <div className="grid gap-3 md:grid-cols-3">
          <div className="rounded-xl border border-border bg-card/50 p-4">
            <p className="mb-2 flex items-center gap-2 text-sm font-medium"><Mic className="size-4 text-accent" />Record</p>
            {rec ? (
              <div className="space-y-2"><div className="flex items-center gap-3"><Waveform analyser={analyser} bars={26} className="h-8 flex-1" /><span className="font-mono text-sm">{mmss(secs)}</span></div>
                <Button onClick={stopRec} variant="outline" className="w-full gap-2"><Square className="size-4 fill-current" />Stop</Button></div>
            ) : <Button onClick={startRec} disabled={!!job} className="w-full gap-2"><Mic className="size-4" />Start recording</Button>}
          </div>
          <div className="rounded-xl border border-dashed border-border bg-card/50 p-4" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); pick(e.dataTransfer.files) }}>
            <p className="mb-2 flex items-center gap-2 text-sm font-medium"><Upload className="size-4 text-accent" />Upload</p>
            <input ref={fileIn} type="file" hidden accept="audio/*,video/*,.mp3,.wav,.m4a,.ogg,.webm,.flac,.aac,.mp4,.mov,.mkv" onChange={(e) => { pick(e.target.files); e.target.value = '' }} />
            <Button variant="outline" onClick={() => fileIn.current?.click()} disabled={rec || !!job} className="w-full gap-2"><FileAudio className="size-4" />Choose or drop a file</Button>
          </div>
          <div className="rounded-xl border border-border bg-card/50 p-4">
            <p className="mb-2 flex items-center gap-2 text-sm font-medium"><Library className="size-4 text-accent" />From your library</p>
            <select value={docId} onChange={(e) => { const id = e.target.value ? Number(e.target.value) : ''; setDocId(id); setErr(''); if (id !== '') { setBlob(null); setReport(null); getDocVoice(id).then((r) => { setReport(r); setAudioUrl(`/api/documents/${id}/file`) }).catch(() => {}) } }} disabled={rec || !!job} aria-label="Audio or video already in your library" className="w-full rounded-lg border border-border bg-background px-2 py-2 text-sm">
              <option value="">{media.length ? 'Pick a recording…' : 'No audio or video yet'}</option>
              {media.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </div>
        </div>

        {(blob || docId !== '') && !rec && (
          <p className="flex items-center gap-2 text-sm"><FileAudio className="size-4 text-primary" />Ready: <b>{docId !== '' ? media.find((d) => d.id === docId)?.name : blob?.name}</b>{blob && <span className="text-muted-foreground">({(blob.b.size / 1e6).toFixed(1)} MB)</span>}</p>
        )}

        <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm">
          <label className="flex items-center gap-2"><input type="checkbox" className="size-4 accent-[var(--color-primary)]" checked={translate} onChange={(e) => setTranslate(e.target.checked)} />Translate to English</label>
          <label className="flex items-center gap-2" title="Uses a larger speech model: better for Gujarati and noisy audio, but slower"><input type="checkbox" className="size-4 accent-[var(--color-primary)]" checked={accurate} onChange={(e) => setAccurate(e.target.checked)} />High accuracy (slower)</label>
          <label className="flex items-center gap-2" title="Adds the recording and its transcript to Data sources so you can chat about it"><input type="checkbox" className="size-4 accent-[var(--color-primary)]" checked={save} onChange={(e) => setSave(e.target.checked)} />Save to my library</label>
          <span className="flex-1" />
          <Button onClick={analyse} disabled={!ready} className="gap-2"><AudioLines className="size-4" />Analyse voice</Button>
        </div>
        {err && <p role="alert" className="text-sm text-red-400">{err}</p>}
      </div>

      {job && (
        <div className="glass rounded-2xl border border-border p-5" role="status" aria-live="polite">
          <p className="flex items-center gap-2 text-sm font-medium"><Loader2 className="size-4 animate-spin text-accent" />{job.stage}…</p>
          <div className="mt-3 h-2 overflow-hidden rounded-full bg-muted"><div className="h-full rounded-full bg-gradient-to-r from-primary to-accent transition-all duration-500" style={{ width: `${Math.max(4, job.progress * 100)}%` }} /></div>
          <p className="mt-2 text-xs text-muted-foreground">The first analysis after a restart loads the speech model, which can take a minute. {accurate ? 'High accuracy is on, so this is slower.' : ''}</p>
        </div>
      )}

      {report && <VoiceReport r={report} audioUrl={audioUrl} onAskDoc={onAskDoc} />}
    </div>
  )
}
