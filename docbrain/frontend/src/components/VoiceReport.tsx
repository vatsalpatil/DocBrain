import { Download, FileText, MessageSquare, Play } from 'lucide-react'
import { useMemo, useRef, useState } from 'react'
import { downloadExport, type VoiceReport as Report } from '@/api'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

export const EMOTION_COLOR: Record<string, string> = { Angry: '#ef4444', Excited: '#f59e0b', Positive: '#34d399', Calm: '#38bdf8', Neutral: '#94a3b8', Negative: '#fb923c', Sad: '#818cf8', Tense: '#f87171' }
const mmss = (t: number) => `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(Math.floor(t % 60)).padStart(2, '0')}`
const color = (e: string) => EMOTION_COLOR[e] ?? '#94a3b8'

function Chip({ children, tone }: { children: React.ReactNode; tone?: string }) {
  return <span className="inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium" style={tone ? { borderColor: tone + '88', background: tone + '1f', color: tone } : undefined}>{children}</span>
}

/** Emotion over time: coloured bands per segment, energy (solid) and pleasantness (dashed) lines, and a playhead. Click anywhere to seek. */
function Timeline({ r, now, onSeek }: { r: Report; now: number; onSeek: (t: number) => void }) {
  const W = 800, H = 190, P = 14, dur = Math.max(r.duration, r.segments.at(-1)?.end ?? 1, 1)
  const x = (t: number) => P + (t / dur) * (W - 2 * P), y = (v: number) => P + ((1 - (v + 1) / 2) * (H - 2 * P))
  const pts = r.timeline?.length ? r.timeline : r.segments      // short windows when the report has them: the energy line then follows the voice, not just the sentences
  const line = (key: 'arousal' | 'valence') => pts.map((s, i) => `${i ? 'L' : 'M'}${x((s.start + s.end) / 2).toFixed(1)} ${y(s[key]).toFixed(1)}`).join(' ')
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Emotion over time" className="h-auto w-full cursor-pointer rounded-xl border border-border bg-background/40"
      onClick={(e) => { const b = e.currentTarget.getBoundingClientRect(); onSeek(Math.max(0, Math.min(dur, ((e.clientX - b.left) / b.width * W - P) / (W - 2 * P) * dur))) }}>
      {(r.timeline?.length ? r.timeline : r.segments).map((s, i) => <rect key={i} x={x(s.start)} y={P} width={Math.max(2, x(s.end) - x(s.start))} height={H - 2 * P} fill={color(s.emotion)} fillOpacity={0.3}><title>{`${mmss(s.start)} ${s.emotion}`}</title></rect>)}
      <line x1={P} x2={W - P} y1={y(0)} y2={y(0)} stroke="currentColor" strokeOpacity={0.25} strokeDasharray="3 4" />
      <path d={line('arousal')} fill="none" stroke="#8b7bff" strokeWidth={2.6} strokeLinejoin="round" />
      <path d={line('valence')} fill="none" stroke="#22d3ee" strokeWidth={2.2} strokeDasharray="6 5" strokeLinejoin="round" />
      {pts.map((s, i) => <circle key={i} cx={x((s.start + s.end) / 2)} cy={y(s.arousal)} r={3} fill="#8b7bff" />)}
      <line x1={x(now)} x2={x(now)} y1={P - 4} y2={H - P + 4} stroke="#fff" strokeWidth={2} strokeOpacity={0.9} />
      <text x={P + 2} y={P + 10} fontSize="10" fill="currentColor" fillOpacity={0.6}>more energy</text>
      <text x={P + 2} y={H - P - 4} fontSize="10" fill="currentColor" fillOpacity={0.6}>less energy</text>
    </svg>
  )
}

const LANG_LABEL: Record<string, string> = { gu: 'Gujarati', hi: 'Hindi', mr: 'Marathi', en: 'English' }
export function VoiceReport({ r, audioUrl, onAskDoc, onReanalyse }: { r: Report; audioUrl: string | null; onAskDoc?: (docId: number, q: string) => void; onReanalyse?: (lang: string) => void }) {
  const audio = useRef<HTMLAudioElement>(null)
  const [now, setNow] = useState(0)
  const [err, setErr] = useState('')
  const [tab, setTab] = useState<'overview' | 'transcript'>('overview')
  const active = useMemo(() => r.segments.findIndex((s) => now >= s.start && now < s.end), [r, now])
  const seek = (t: number) => { const a = audio.current; if (a) { a.currentTime = t; void a.play().catch(() => {}) } else setNow(t) }
  const native = r.language !== 'en'
  const exportAs = async (fmt: string) => { try { setErr(''); await downloadExport(fmt, r.markdown, 'voice-report') } catch (e) { setErr((e as Error).message) } }
  const tiles: [string, string][] = [['Speech', `${r.stats.speech_seconds}s`], ['Pauses', `${r.stats.pause_seconds}s`], ['Pace', `${r.stats.words_per_minute} words/min`],
    ['Pitch', r.stats.pitch_hz ? `${r.stats.pitch_hz} Hz` : 'n/a'], ['Pitch movement', `${r.stats.pitch_variation_semitones} semitones`], ['Loudness', `${r.stats.loudness_db} dB`]]
  return (
    <div className="space-y-4">
      <div className="glass rounded-2xl border border-border p-5">
        <div className="flex flex-wrap items-center gap-4">
          <div className="grid size-16 place-items-center rounded-2xl text-4xl" style={{ background: color(r.overall.emotion) + '22' }} aria-hidden="true">{r.overall.emoji}</div>
          <div className="min-w-0 flex-1">
            <p className="text-xs uppercase tracking-wider text-muted-foreground">Overall tone of voice</p>
            <h2 className="text-2xl font-bold" style={{ color: color(r.overall.emotion) }}>{r.overall.emotion} <span className="text-sm font-normal text-muted-foreground">{Math.round(r.overall.confidence * 100)}% sure · {r.overall.energy_trend} energy</span></h2>
            <div className="mt-2 flex flex-wrap gap-1.5">
              <Chip tone="#8b7bff">{r.language_name}{r.language_probability ? ` · ${Math.round(r.language_probability * 100)}% sure` : ''}</Chip>
              <Chip>{mmss(r.duration)} long</Chip>
              {r.accuracy_level && <Chip>Accuracy: {r.accuracy_level}</Chip>}
              <Chip tone={r.overall.sentiment === 'negative' ? '#f87171' : r.overall.sentiment === 'positive' ? '#34d399' : '#94a3b8'}>Words: {r.overall.sentiment}</Chip>
              {r.translation_engine && <Chip>English by {r.translation_engine === 'ai' ? 'the AI model' : r.translation_engine === 'whisper' ? 'Whisper' : r.translation_engine}</Chip>}
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            {r.doc_id && onAskDoc && <Button size="sm" onClick={() => onAskDoc(r.doc_id!, 'Summarise this recording and tell me the main points.')} className="gap-2"><MessageSquare className="size-4" />Ask about it</Button>}
            {['md', 'docx', 'pdf'].map((f) => <Button key={f} size="sm" variant="outline" onClick={() => exportAs(f)} className="gap-1.5 uppercase"><Download className="size-3.5" />{f}</Button>)}
          </div>
        </div>
        {err && <p role="alert" className="mt-2 text-sm text-red-400">{err}</p>}
      </div>

      {r.accuracy_lowered && (
        <p role="status" className="rounded-xl border border-border bg-card/60 p-3 text-sm text-muted-foreground"><b className="text-foreground">Accuracy was lowered automatically.</b> {r.accuracy_lowered} More free memory on the server allows the higher levels.</p>
      )}
      {r.language_confident === false && onReanalyse && (
        <div role="alert" className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-3 text-sm">
          <p className="font-medium text-amber-300">I am not sure this is {r.language_name}.</p>
          <p className="mt-0.5 text-muted-foreground">Gujarati, Hindi and Marathi sound alike, and short sentences mixed with English are hard to tell apart. If the transcript looks wrong, analyse it again as:</p>
          <div className="mt-2 flex flex-wrap gap-2">{['gu', 'hi', 'mr', 'en'].filter((l) => l !== r.language).map((l) => <button key={l} type="button" onClick={() => onReanalyse(l)} className="rounded-full border border-amber-500/50 px-3 py-1 text-xs font-medium hover:bg-amber-500/20">{LANG_LABEL[l]}{l === r.language_runner_up ? ' (next most likely)' : ''}</button>)}</div>
        </div>
      )}
      {r.audio_quality && (r.audio_quality.too_quiet || r.audio_quality.noisy || r.audio_quality.clipped_pct > 1) && (
        <p role="status" className="rounded-xl border border-border bg-card/60 p-3 text-sm text-muted-foreground">
          {r.audio_quality.clipped_pct > 1 ? 'The recording is too loud and distorts (the microphone is overloaded): move a little further from it or lower its input volume. ' : ''}
          {r.audio_quality.too_quiet ? 'The recording is very quiet, so it was raised before listening. Speaking closer to the microphone gives a better result. ' : ''}
          {r.audio_quality.noisy ? 'There is a lot of background noise compared with the voice. A quieter room or a closer microphone helps.' : ''}
        </p>
      )}
      {r.recording_quality_warning && (
        <p role="status" className="rounded-xl border border-border bg-card/60 p-3 text-sm text-muted-foreground">Parts of this recording were hard to hear (noise, music, or several voices), so some words may be wrong. Lines marked "unsure" below are the least reliable. The High accuracy switch can help.</p>
      )}

      <div className="sticky top-0 z-20 -mx-1 flex gap-1 rounded-xl border border-border bg-background/90 p-1 backdrop-blur" role="tablist" aria-label="Report sections">
        {([['overview', 'Overview'], ['transcript', `Transcript (${r.segments.length})`]] as const).map(([id, label]) => <button key={id} type="button" role="tab" aria-selected={tab === id} onClick={() => setTab(id)} className={cn('flex-1 rounded-lg px-3 py-2 text-sm font-medium transition focus-visible:outline-2 focus-visible:outline-primary', tab === id ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-muted')}>{label}</button>)}
      </div>

      {tab === 'overview' && <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">{tiles.map(([k, v]) => <div key={k} className="rounded-xl border border-border bg-card/60 p-3"><p className="text-xs text-muted-foreground">{k}</p><p className="text-sm font-semibold">{v}</p></div>)}</div>}

      {tab === 'overview' && <div className="glass space-y-3 rounded-2xl border border-border p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-semibold">How the voice moves</h3>
          <span className="flex items-center gap-3 text-xs text-muted-foreground"><span className="flex items-center gap-1"><i className="inline-block h-0.5 w-5 bg-[#8b7bff]" />energy</span><span className="flex items-center gap-1"><i className="inline-block h-0.5 w-5 border-t-2 border-dashed border-[#22d3ee]" />pleasantness</span></span></div>
        {audioUrl && <audio ref={audio} src={audioUrl} controls onTimeUpdate={(e) => setNow(e.currentTarget.currentTime)} className="w-full" />}
        <Timeline r={r} now={now} onSeek={seek} />
        <div className="flex h-3 w-full overflow-hidden rounded-full" role="img" aria-label="Share of each emotion">{r.distribution.map((d) => <span key={d.emotion} style={{ width: `${d.share * 100}%`, background: color(d.emotion) }} title={`${d.emotion} ${Math.round(d.share * 100)}%`} />)}</div>
        {r.arc && r.arc.length > 1 && (
          <p className="flex flex-wrap items-center gap-1.5 text-sm" aria-label="How the feeling changed">
            <span className="text-muted-foreground">How it changed:</span>
            {r.arc.map((a, i) => <span key={i} className="inline-flex items-center gap-1.5">{i > 0 && <span className="text-muted-foreground">→</span>}<Chip tone={color(a.emotion)}>{a.emoji} {a.emotion} <span className="font-mono opacity-70">{mmss(a.start)}</span></Chip></span>)}
          </p>
        )}
        <div className="flex flex-wrap gap-1.5">{r.distribution.map((d) => <Chip key={d.emotion} tone={color(d.emotion)}>{d.emoji} {d.emotion} {Math.round(d.share * 100)}%</Chip>)}</div>
        {!!r.mismatches.length && (
          <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-3 text-sm">
            <p className="font-medium text-amber-300">Tone and words disagree in {r.mismatches.length} place{r.mismatches.length > 1 ? 's' : ''}</p>
            <ul className="mt-1 space-y-1 text-muted-foreground">{r.mismatches.map((m) => <li key={m.index}><button type="button" onClick={() => seek(r.segments[m.index].start)} className="mr-1 font-mono text-amber-300 underline-offset-2 hover:underline">{m.time}</button>the words are {m.words}, the voice sounds {m.tone}: <i>{m.text}</i></li>)}</ul>
          </div>
        )}
      </div>}

      {tab === 'overview' && (r.summary || r.key_points.length > 0 || r.action_items.length > 0) && (
        <div className="glass rounded-2xl border border-border p-5">
          <h3 className="mb-2 flex items-center gap-2 font-semibold"><FileText className="size-4 text-accent" />What was said</h3>
          {r.summary && <p className="text-sm">{r.summary}</p>}
          <div className="mt-3 grid gap-4 sm:grid-cols-2">
            {r.key_points.length > 0 && <div><p className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Key points</p><ul className="list-disc space-y-1 pl-5 text-sm">{r.key_points.map((k, i) => <li key={i}>{k}</li>)}</ul></div>}
            {r.action_items.length > 0 && <div><p className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Action items</p><ul className="space-y-1 text-sm">{r.action_items.map((k, i) => <li key={i} className="flex gap-2"><span className="mt-0.5 size-4 shrink-0 rounded border border-border" />{k}</li>)}</ul></div>}
          </div>
          {r.topics.length > 0 && <div className="mt-3 flex flex-wrap gap-1.5">{r.topics.map((t) => <Chip key={t}>{t}</Chip>)}</div>}
        </div>
      )}

      {tab === 'transcript' && <div className="glass rounded-2xl border border-border p-4 sm:p-5">
        <h3 className="mb-3 font-semibold">Transcript{native ? ` in ${r.language_name}, with English` : ''}</h3>
        <ol className="space-y-2">
          {r.segments.map((s, i) => (
            <li key={i} className={cn('rounded-xl border p-3 transition', i === active ? 'border-primary bg-primary/10' : 'border-border bg-card/40')}>
              <div className="flex flex-wrap items-center gap-2">
                <button type="button" onClick={() => seek(s.start)} className="flex items-center gap-1 rounded-md bg-muted px-2 py-0.5 font-mono text-xs hover:bg-border" aria-label={`Play from ${mmss(s.start)}`}><Play className="size-3" />{mmss(s.start)}</button>
                <Chip tone={color(s.emotion)}>{s.emoji} {s.emotion} {Math.round(s.confidence * 100)}%</Chip>
                {s.unsure && <Chip tone="#f59e0b">unsure</Chip>}
              </div>
              <p className="mt-1.5 text-[15px] leading-relaxed" lang={r.language}>{s.text}</p>
              {native && s.en && <p className="mt-0.5 text-sm text-muted-foreground">{s.en}</p>}
            </li>
          ))}
        </ol>
        <p className="mt-3 text-xs text-muted-foreground">{r.note}</p>
      </div>}
    </div>
  )
}
