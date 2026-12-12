import { useCallback, useEffect, useRef, useState } from 'react'
import { transcribe, warmupSTT } from '@/api'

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
  const cb = useRef(onText); cb.current = onText
  const s = useRef<{ stream?: MediaStream; ctx?: AudioContext; rec?: any; mr?: MediaRecorder; chunks: Blob[]; timers: number[]; running: boolean; inflight: boolean; restarts: number; muted: boolean; engine: string | null }>({ chunks: [], timers: [], running: false, inflight: false, restarts: 0, muted: false, engine: null })

  const cleanup = useCallback(() => {
    const x = s.current
    x.timers.forEach((t) => window.clearInterval(t)); x.timers = []
    x.stream?.getTracks().forEach((t) => t.stop()); x.ctx?.close().catch(() => {})
    x.stream = undefined; x.ctx = undefined; x.rec = undefined; x.mr = undefined; x.chunks = []; x.running = false; x.inflight = false; x.engine = null
    setAnalyser(null); setEngine(null); setPhase('idle'); setSeconds(0)
  }, [])
  useEffect(() => () => { s.current.muted = true; try { s.current.rec?.abort?.() } catch { /* already stopped */ } cleanup() }, [cleanup])

  const sendWhisper = useCallback(async (final: boolean) => {
    const x = s.current
    if (!x.chunks.length || (x.inflight && !final)) return
    x.inflight = true
    try {
      const { text } = await transcribe(new Blob(x.chunks, { type: x.mr?.mimeType || 'audio/webm' }), langRef.current)
      if (!x.muted && (x.running || final) && text) cb.current(text.trim())
    } catch (e) { if (!x.muted) setError((e as Error).message) }
    x.inflight = false
  }, [])

  const startWhisper = useCallback(() => {
    const x = s.current
    if (!x.stream) return
    x.engine = 'whisper'; setEngine('whisper'); void warmupSTT()
    const mr = new MediaRecorder(x.stream)
    x.mr = mr; x.chunks = []
    mr.ondataavailable = (e) => e.data.size && x.chunks.push(e.data)
    mr.start(1000)
    x.timers.push(window.setInterval(() => { void sendWhisper(false) }, 2200))
  }, [sendWhisper])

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
    setError('')
    if (!navigator.mediaDevices?.getUserMedia) return setError('This browser cannot record audio.')
    try { x.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }) }
    catch { return setError('Microphone unavailable or permission denied.') }
    x.running = true; x.muted = false; x.restarts = 0
    try {
      const ctx = new AudioContext(); const an = ctx.createAnalyser(); an.fftSize = 128; an.smoothingTimeConstant = 0.75
      ctx.createMediaStreamSource(x.stream).connect(an); x.ctx = ctx; setAnalyser(an)
    } catch { /* animation only: dictation still works */ }
    setPhase('listening'); setSeconds(0)
    x.timers.push(window.setInterval(() => setSeconds((v) => { if (v + 1 >= MAX_SECONDS) stopRef.current(); return v + 1 }), 1000))
    const Ctor = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
    // Gujarati and Hindi: our own speech models do better than the browser's on mixed-language speech (Gujarati with English words), so use them directly
    const local = langRef.current === 'gu' || langRef.current === 'hi'
    if (Ctor && !sessionStorage.getItem(FAILED) && !local) startBrowser(Ctor); else startWhisper()
  }, [startBrowser, startWhisper])

  const stop = useCallback(async () => {
    const x = s.current
    if (!x.running) return
    x.running = false
    if (x.engine === 'browser' && x.rec) { setPhase('finishing'); try { x.rec.stop() } catch { cleanup() }; window.setTimeout(cleanup, 1500); return }
    if (x.mr && x.mr.state !== 'inactive') {
      setPhase('finishing')
      await new Promise<void>((res) => { x.mr!.onstop = () => res(); x.mr!.stop() })
      // never hang: wait for the last transcription for a few seconds at most (the text so far is already in the box)
      await Promise.race([sendWhisper(true), new Promise((res) => window.setTimeout(res, 6000))])
    }
    cleanup()
  }, [cleanup, sendWhisper])
  const stopRef = useRef(stop); stopRef.current = stop

  /** Stop without delivering any more text (used when the message is sent mid-dictation). */
  const cancel = useCallback(() => { s.current.muted = true; s.current.running = false; try { s.current.rec?.abort?.() } catch { /* ignore */ } cleanup() }, [cleanup])

  /** While "finishing": stop waiting and keep the text that is already there. */
  const skip = useCallback(() => { s.current.muted = true; cleanup() }, [cleanup])

  return { phase, active: phase !== 'idle', engine, seconds, error, analyser, start, stop, cancel, skip }
}
