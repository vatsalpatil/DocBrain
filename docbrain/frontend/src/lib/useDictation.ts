import { useCallback, useEffect, useRef, useState } from 'react'
import { refineText, transcribe, warmupSTT } from '@/api'
import { Segmenter, toWav16k } from '@/lib/liveChunks'

/* eslint-disable @typescript-eslint/no-explicit-any */
type Phase = 'idle' | 'listening' | 'finishing'
const MAX_SECONDS = 180
const FAILED = 'docbrain.speechRecognitionFailed'

/**
 * Live dictation: text appears while you speak.
 *  - engine "browser": the Web Speech API (Chrome, Edge, Safari) streams interim words instantly.
 *  - engine "whisper": used when that API is missing or blocked (Brave, Firefox): the audio so far is sent to the local Whisper model every ~2 s, so the text keeps updating while you talk.
 * onText always receives the full dictated text so far (the caller adds it to whatever was already typed).
 */
/** Speech language: 'auto' (the browser's), 'en', 'hi' (Hindi), 'gu' (Gujarati) or 'mr' (Marathi). They come back in their own script. */
const BCP: Record<string, string> = { hi: 'hi-IN', gu: 'gu-IN', mr: 'mr-IN', en: 'en-IN' }
export function useDictation(onText: (text: string) => void, lang = 'auto') {
  const langRef = useRef(lang); langRef.current = lang
  const [phase, setPhase] = useState<Phase>('idle')
  const [engine, setEngine] = useState<'browser' | 'whisper' | null>(null)
  const [seconds, setSeconds] = useState(0)
  const [error, setError] = useState('')
  const [analyser, setAnalyser] = useState<AnalyserNode | null>(null)
  const [heard, setHeard] = useState('')                 // the language the last recording was understood as (empty when none can be retried)
  const [busy, setBusy] = useState(false)
  const [eta, setEta] = useState({ left: 0, pct: 0 })      // while converting: seconds left (counts DOWN) and how far along, from an estimate that learns how fast this server is
  const last = useRef<Blob | null>(null)
  const [refining, setRefining] = useState(false)             // the accurate second reading is running in the background
  const [refined, setRefined] = useState<{ draft: string; better: string } | null>(null)
  const refineGen = useRef(0)
  // live conversion: each sentence is sent as soon as the speaker pauses, so little is left to do when Done is pressed
  const live = useRef<{ seg?: Segmenter; proc?: ScriptProcessorNode; seq: number; texts: string[]; pending: number; lang: string; lastLen: number; waiters: (() => void)[]; poor?: boolean }>({ seq: 0, texts: [], pending: 0, lang: '', lastLen: 2, waiters: [] })
  const cb = useRef(onText); cb.current = onText
  const s = useRef<{ stream?: MediaStream; ctx?: AudioContext; rec?: any; mr?: MediaRecorder; chunks: Blob[]; timers: number[]; running: boolean; inflight: boolean; inflight_n: number; lang: string; langVotes: Record<string, number>; committed: string; interim: string; finalSeq: number; endSegment?: () => Promise<void>; restarts: number; muted: boolean; engine: string | null; t0?: number; peak?: number }>({ chunks: [], timers: [], running: false, inflight: false, inflight_n: 0, lang: '', langVotes: {}, committed: '', interim: '', finalSeq: 0, restarts: 0, muted: false, engine: null })

  const cleanup = useCallback(() => {
    const x = s.current
    x.timers.forEach((t) => window.clearInterval(t)); x.timers = []
    try { live.current.proc?.disconnect() } catch { /* already gone */ }
    live.current.proc = undefined; live.current.seg = undefined
    x.stream?.getTracks().forEach((t) => t.stop()); x.ctx?.close().catch(() => {})
    x.stream = undefined; x.ctx = undefined; x.rec = undefined; x.mr = undefined; x.chunks = []; x.running = false; x.inflight = false; x.engine = null
    setAnalyser(null); setEngine(null); setPhase('idle'); setSeconds(0)
  }, [])
  useEffect(() => () => { s.current.muted = true; try { s.current.rec?.abort?.() } catch { /* already stopped */ } cleanup() }, [cleanup])

  /** The local engine: it records everything you say, and when you press Done the whole recording is converted once, with the most accurate model the server can afford. No half-finished guesses appear in between. */
  const startWhisper = useCallback(() => {
    const x = s.current
    if (!x.stream) return
    x.engine = 'whisper'; setEngine('whisper'); void warmupSTT()      // loads the models now, while you speak
    x.chunks = []
    const mime = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus'].find((m) => MediaRecorder.isTypeSupported?.(m))
    const mr = new MediaRecorder(x.stream, mime ? { mimeType: mime, audioBitsPerSecond: 128000 } : undefined)
    x.t0 = Date.now(); x.peak = 0
    x.mr = mr
    mr.ondataavailable = (e) => e.data.size && x.chunks.push(e.data)
    mr.start(500)
    const L = live.current
    L.seq = 0; L.texts = []; L.pending = 0; L.lang = ''; L.lastLen = 2; L.waiters = []; L.seg = undefined; L.poor = false
    const ctx = x.ctx
    if (ctx && x.stream && typeof ctx.createScriptProcessor === 'function') {
      try {
        const emit = () => { if (!x.muted) cb.current(L.texts.filter(Boolean).join(' ').replace(/\s+/g, ' ').trim()) }
        const send = (pcm: Float32Array[], secs: number) => {
          const n = L.seq++; L.pending++; L.lastLen = secs
          const attempt = (left: number): Promise<{ text: string; language?: string; poor?: boolean }> =>
            transcribe(toWav16k(pcm, ctx.sampleRate), langRef.current, true, L.lang || localStorage.getItem('docbrain.lastSpoken') || '', !!L.lang).catch((e) => (left > 0 ? attempt(left - 1) : Promise.reject(e)))
          void attempt(1).then((r) => {
            L.texts[n] = (r.text || '').trim()
            if (r.poor) L.poor = true
            if (r.text && r.language && ['gu', 'hi', 'en', 'mr'].includes(r.language) && langRef.current === 'auto') L.lang = r.language
          }).catch(() => { L.texts[n] = '' }).finally(() => { L.pending--; emit(); if (L.pending === 0) L.waiters.splice(0).forEach((w) => w()) })
        }
        L.seg = new Segmenter(ctx.sampleRate, send)
        const proc = ctx.createScriptProcessor(4096, 1, 1)
        ctx.createMediaStreamSource(x.stream).connect(proc); proc.connect(ctx.destination)       // (it writes no sound: the output stays silent)
        proc.onaudioprocess = (e) => L.seg?.push(new Float32Array(e.inputBuffer.getChannelData(0)))
        L.proc = proc
      } catch { L.seg = undefined }                    // no live capture here: the whole recording is converted once Done is pressed, as before
    }
  }, [])

  const startBrowser = useCallback((Ctor: any) => {
    const x = s.current
    x.engine = 'browser'; setEngine('browser')
    const r = new Ctor()
    r.continuous = true; r.interimResults = true; r.lang = BCP[langRef.current] || navigator.language || 'en-US'
    let finalText = ''
    r.onresult = (e: any) => {
      let interim = ''
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const t = e.results[i][0].transcript
        if (e.results[i].isFinal) finalText += t; else interim += t
      }
      if (!x.muted) cb.current((finalText + interim).replace(/\s+/g, ' ').trim())
    }
    r.onerror = (e: any) => {
      if (['network', 'service-not-allowed', 'language-not-supported'].includes(e.error)) {
        // The browser blocks cloud speech (Brave, some builds): switch to the local Whisper engine.
        sessionStorage.setItem(FAILED, '1'); x.rec = undefined
        if (x.running) startWhisper()
      } else if (e.error === 'not-allowed') { setError('Microphone permission was denied.'); x.running = false; cleanup() }
    }
    r.onend = () => { // Chrome ends the session after a pause: keep listening until the user stops
      if (x.running && x.engine === 'browser' && x.rec === r && x.restarts++ < 40) { try { r.start() } catch { /* already started */ } }
      else if (!x.running && x.engine === 'browser') cleanup()
    }
    x.rec = r
    try { r.start() } catch { sessionStorage.setItem(FAILED, '1'); x.rec = undefined; startWhisper() }
  }, [cleanup, startWhisper])

  const start = useCallback(async () => {
    const x = s.current
    if (x.running) return
    setError(''); setHeard(''); last.current = null; refineGen.current++; setRefining(false); setRefined(null)
    if (!navigator.mediaDevices?.getUserMedia) return setError(window.isSecureContext ? 'This browser cannot record audio.' : 'Recording needs a secure (https) address.')
    // the browser's own noise suppression smears consonant clusters (ક્ષ, શ્ર) and hurts speech recognition: it is off, and the server cleans the level and hum instead
    try { x.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: false, autoGainControl: false, channelCount: 1 } }) }
    catch (e) {
      const n = (e as DOMException).name
      return setError(n === 'NotAllowedError' || n === 'SecurityError' ? 'The browser blocked the microphone. Click the lock icon next to the address, allow Microphone, then try again.'
        : n === 'NotFoundError' ? 'No microphone was found. Plug one in, then try again.'
        : n === 'NotReadableError' ? 'The microphone is being used by another app. Close it and try again.'
        : 'Microphone unavailable.')
    }
    x.stream.getAudioTracks()[0]?.addEventListener('ended', () => { setError('The microphone was disconnected.'); void stopRef.current() })
    x.running = true; x.muted = false; x.restarts = 0
    try {
      const ctx = new AudioContext(); void ctx.resume().catch(() => {}); const an = ctx.createAnalyser(); an.fftSize = 128; an.smoothingTimeConstant = 0.75
      ctx.createMediaStreamSource(x.stream).connect(an); x.ctx = ctx; setAnalyser(an)
      const buf = new Uint8Array(an.fftSize)
      x.timers.push(window.setInterval(() => { an.getByteTimeDomainData(buf); let m = 0; for (const v of buf) m = Math.max(m, Math.abs(v - 128)); x.peak = Math.max(x.peak ?? 0, m) }, 150))
    } catch { /* animation only: dictation still works */ }
    setPhase('listening'); setSeconds(0)
    x.timers.push(window.setInterval(() => setSeconds((v) => { if (v + 1 >= MAX_SECONDS) stopRef.current(); return v + 1 }), 1000))
    const Ctor = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
    // Gujarati and Hindi: our own speech models do better than the browser's on mixed-language speech (Gujarati with English words), so use them directly
    const local = true      // always our own models: one clean result after Done, never the browser's half-finished guesses
    if (Ctor && !sessionStorage.getItem(FAILED) && !local) startBrowser(Ctor); else startWhisper()
  }, [startBrowser, startWhisper])

  const stop = useCallback(async () => {
    const x = s.current
    if (!x.running) return
    x.running = false
    if (x.engine === 'browser' && x.rec) { setPhase('finishing'); try { x.rec.stop() } catch { cleanup() }; window.setTimeout(cleanup, 1500); return }
    const L = live.current
    if (x.engine === 'whisper' && L.seg) {
      setPhase('finishing'); setSeconds(0); setEta({ left: 2, pct: 0 })
      await new Promise((r) => window.setTimeout(r, 400))      // keep listening a moment so the last word is not cut off
      const segm = L.seg
      if (segm.seconds < 0.7) { if (!x.muted) setError('That was too short. Hold on a little longer while you speak.'); cleanup(); return }
      segm.flush()
      const factor = Math.min(4, Math.max(0.5, Number(localStorage.getItem('docbrain.sttFactor')) || 1))
      const base = L.pending ? (2.5 + 0.6 * L.lastLen) + 3.5 * (L.pending - 1) : 0.4, est = base * factor, t1 = Date.now()
      setEta({ left: est, pct: 0 })
      const tm = window.setInterval(() => { const el = (Date.now() - t1) / 1000; setEta({ left: Math.max(0, est - el), pct: Math.min(0.96, el / Math.max(est, 0.1)) }) }, 200); x.timers.push(tm)
      if (L.pending) await new Promise<void>((res) => L.waiters.push(res))
      if (L.pending === 0 && base > 1) localStorage.setItem('docbrain.sttFactor', String(Math.min(4, Math.max(0.5, 0.5 * factor + 0.5 * ((Date.now() - t1) / 1000 / base)))))
      last.current = toWav16k(segm.everything, x.ctx?.sampleRate ?? 48000)
      const text = L.texts.filter(Boolean).join(' ').replace(/\s+/g, ' ').trim()
      if (!x.muted && text) {
        cb.current(text); setHeard(L.lang || (langRef.current !== 'auto' ? langRef.current : '')); if (L.lang) localStorage.setItem('docbrain.lastSpoken', L.lang)
        // fast draft first, accuracy second: the larger model reads the whole recording in the background and its text replaces the draft when it is better
        const rl = L.lang || (langRef.current !== 'auto' ? langRef.current : ''), wav = last.current, gen = ++refineGen.current
        if (wav && ['gu', 'hi', 'mr'].includes(rl)) {
          setRefining(true); setRefined(null)
          void refineText(wav, rl).then((r) => {
            const better = (r.text || '').trim()
            if (gen !== refineGen.current || !better || better === text) return
            if (better.split(/\s+/).length < 0.7 * text.split(/\s+/).length) return        // a shorter text means words were lost: keep the draft
            setRefined({ draft: text, better })
          }).catch(() => {}).finally(() => { if (gen === refineGen.current) setRefining(false) })
        }
      }
      else if (!x.muted && (x.peak ?? 0) <= 3) setError('No sound was picked up. Check that your microphone is not muted, then try again.')
      else if (!x.muted) setError(L.poor ? 'Your voice was too quiet, or the room too noisy, to make out any words. Move closer to the microphone (or to a quieter place) and try again.' : 'No words were recognised. Speak a little closer to the microphone and try again.')
      cleanup(); return
    }
    if (x.engine === 'whisper' && x.mr && x.mr.state !== 'inactive') {
      setPhase('finishing'); setSeconds(0); setEta({ left: 3, pct: 0 })
      const mime = x.mr.mimeType || 'audio/webm'
      await new Promise((r) => window.setTimeout(r, 400))      // people press Done while the last word is still fading: keep listening a moment so it is not cut off
      await new Promise<void>((res) => { x.mr!.onstop = () => res(); x.mr!.stop() })
      const dur = Math.max(1, (Date.now() - (x.t0 ?? Date.now())) / 1000), known = !!localStorage.getItem('docbrain.lastSpoken') && langRef.current === 'auto' || langRef.current !== 'auto'
      const factor = Math.min(4, Math.max(0.5, Number(localStorage.getItem('docbrain.sttFactor')) || 1))
      const base = ((known ? 0 : 3) + 2.5 + 0.6 * dur), est = base * factor, t1 = Date.now()
      setEta({ left: est, pct: 0 })
      const t = window.setInterval(() => { const el = (Date.now() - t1) / 1000; setEta({ left: Math.max(0, est - el), pct: Math.min(0.96, el / est) }) }, 200); x.timers.push(t)
      try {
        if (Date.now() - (x.t0 ?? 0) < 700) throw new Error('That was too short. Hold on a little longer while you speak.')
        last.current = new Blob(x.chunks, { type: mime })
        const { text, silent, language } = await transcribe(last.current, langRef.current, true, localStorage.getItem('docbrain.lastSpoken') || '')
        localStorage.setItem('docbrain.sttFactor', String(Math.min(4, Math.max(0.5, 0.5 * factor + 0.5 * ((Date.now() - t1) / 1000 / base)))))      // next time the countdown is closer to what this server really takes
        if (language && ['gu', 'hi', 'en', 'mr'].includes(language)) localStorage.setItem('docbrain.lastSpoken', language)
        if (!x.muted && text) { cb.current(text.trim()); setHeard(language || (langRef.current !== 'auto' ? langRef.current : '')) }
        else if (!x.muted && (silent || (x.peak ?? 0) <= 3)) setError('No sound was picked up. Check that your microphone is not muted, then try again.')
        else if (!x.muted) setError('No words were recognised. Speak a little closer to the microphone and try again.')
      } catch (e) { if (!x.muted) setError((e as Error).message) }
    }
    cleanup()
  }, [cleanup])
  const stopRef = useRef(stop); stopRef.current = stop

  /** The last recording understood again as another language (when the first guess was wrong). */
  const retry = useCallback(async (l: string) => {
    if (!last.current || busy) return
    setBusy(true); setError('')
    try { const { text, language } = await transcribe(last.current, l, true); if (text) { cb.current(text.trim()); setHeard(language || l); localStorage.setItem('docbrain.lastSpoken', l) } else setError('No words were recognised in that language.') }
    catch (e) { setError((e as Error).message) }
    setBusy(false)
  }, [busy])

  /** Stop without delivering any more text (used when the message is sent mid-dictation). */
  const cancel = useCallback(() => { s.current.muted = true; s.current.running = false; setHeard(''); last.current = null; refineGen.current++; setRefining(false); setRefined(null); try { s.current.rec?.abort?.() } catch { /* ignore */ } cleanup() }, [cleanup])

  /** While "finishing": stop waiting and keep the text that is already there. */
  const skip = useCallback(() => { s.current.muted = true; cleanup() }, [cleanup])

  return { phase, active: phase !== 'idle', engine, seconds, eta, error, analyser, heard, busy, retry, refining, refined, clearRefined: () => setRefined(null), start, stop, cancel, skip }
}
