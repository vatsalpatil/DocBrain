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
  const [pending, setPending] = useState(0)       // speech-to-text requests still being worked on: the screen shows a 'transcribing' animation while this is above zero
  const [error, setError] = useState('')
  const [analyser, setAnalyser] = useState<AnalyserNode | null>(null)
  const cb = useRef(onText); cb.current = onText
  const s = useRef<{ stream?: MediaStream; ctx?: AudioContext; rec?: any; mr?: MediaRecorder; chunks: Blob[]; timers: number[]; running: boolean; inflight: boolean; inflight_n: number; lang: string; langVotes: Record<string, number>; committed: string; interim: string; finalSeq: number; endSegment?: () => Promise<void>; restarts: number; muted: boolean; engine: string | null }>({ chunks: [], timers: [], running: false, inflight: false, inflight_n: 0, lang: '', langVotes: {}, committed: '', interim: '', finalSeq: 0, restarts: 0, muted: false, engine: null })

  const cleanup = useCallback(() => {
    const x = s.current
    x.timers.forEach((t) => window.clearInterval(t)); x.timers = []
    x.stream?.getTracks().forEach((t) => t.stop()); x.ctx?.close().catch(() => {})
    x.stream = undefined; x.ctx = undefined; x.rec = undefined; x.mr = undefined; x.chunks = []; x.running = false; x.inflight = false; x.engine = null
    setAnalyser(null); setEngine(null); setPhase('idle'); setSeconds(0); setPending(0)
  }, [])
  useEffect(() => () => { s.current.muted = true; try { s.current.rec?.abort?.() } catch { /* already stopped */ } cleanup() }, [cleanup])

  /** The local engine: speech is cut into sentences at the pauses. While you speak, the sentence so far is sent every ~1.2 s (so words appear almost at once); when you pause it is sent once more with the accurate model and kept. */
  const sendSegment = useCallback(async (chunks: Blob[], mime: string, final: boolean, seq: number) => {
    const x = s.current
    if (!chunks.length) return
    setPending((n) => n + 1); x.inflight_n++
    try {
      const lang = x.lang || langRef.current
      const { text, language } = await transcribe(new Blob(chunks, { type: mime }), lang, final)
      if (x.muted || !text) return
      if (langRef.current === 'auto' && language && !x.lang) { x.langVotes[language] = (x.langVotes[language] || 0) + 1; if (x.langVotes[language] >= 2) x.lang = language }   // the language is found from the first sentences, then kept
      if (final) { x.committed = (x.committed + ' ' + text.trim()).trim(); x.interim = ''; x.finalSeq = Math.max(x.finalSeq, seq) }
      else if (seq > x.finalSeq) x.interim = text.trim()
      cb.current((x.committed + ' ' + x.interim).replace(/\s+/g, ' ').trim())
    } catch (e) { if (!x.muted) setError((e as Error).message) }
    finally { setPending((n) => Math.max(0, n - 1)); x.inflight_n = Math.max(0, x.inflight_n - 1) }
  }, [])

  const startWhisper = useCallback(() => {
    const x = s.current
    if (!x.stream) return
    x.engine = 'whisper'; setEngine('whisper'); void warmupSTT()
    x.committed = ''; x.interim = ''; x.finalSeq = 0; x.lang = ''; x.langVotes = {}
    let seq = 0, mr: MediaRecorder | null = null, chunks: Blob[] = [], quiet = 0, speaking = false, segStart = 0, lastSend = 0, sending = false
    const an = x.ctx ? x.ctx.createAnalyser() : null
    if (an && x.ctx && x.stream) { an.fftSize = 1024; x.ctx.createMediaStreamSource(x.stream).connect(an) }
    const buf = new Uint8Array(an?.fftSize || 1)
    const level = () => { if (!an) return 1; an.getByteTimeDomainData(buf); let m = 0; for (let i = 0; i < buf.length; i++) m = Math.max(m, Math.abs(buf[i] - 128)); return m / 128 }
    const begin = () => {
      chunks = []; seq++; speaking = true; segStart = lastSend = Date.now()
      mr = new MediaRecorder(x.stream!); x.mr = mr
      mr.ondataavailable = (e) => e.data.size && chunks.push(e.data)
      mr.start(250)
    }
    const end = async () => {
      const cur = mr, mySeq = seq, mime = cur?.mimeType || 'audio/webm'
      speaking = false; mr = null
      if (!cur || cur.state === 'inactive') return
      await new Promise<void>((res) => { cur.onstop = () => res(); cur.stop() })
      void sendSegment(chunks.slice(), mime, true, mySeq)
    }
    x.endSegment = end
    x.timers.push(window.setInterval(() => {
      const lv = level()
      if (lv > 0.035) { quiet = 0; if (!speaking && x.running) begin() } else quiet++
      if (speaking && mr) {
        const now = Date.now()
        if (quiet >= 7 || now - segStart > 14000) { void end(); return }          // about 0.7 s of silence, or a very long sentence: close it
        if (!sending && now - lastSend > 1100 && chunks.length > 1) {
          lastSend = now; sending = true
          void sendSegment(chunks.slice(), mr.mimeType || 'audio/webm', false, seq).finally(() => { sending = false })
        }
      }
    }, 100))
  }, [sendSegment])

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
    const local = langRef.current !== 'en'     // everything but English: our own models (the browser's engine is not good with Indian languages and mixed speech)
    if (Ctor && !sessionStorage.getItem(FAILED) && !local) startBrowser(Ctor); else startWhisper()
  }, [startBrowser, startWhisper])

  const stop = useCallback(async () => {
    const x = s.current
    if (!x.running) return
    x.running = false
    if (x.engine === 'browser' && x.rec) { setPhase('finishing'); try { x.rec.stop() } catch { cleanup() }; window.setTimeout(cleanup, 1500); return }
    if (x.engine === 'whisper') {
      setPhase('finishing')
      // close the sentence being spoken and wait (a few seconds at most) for its accurate text; what is already in the box stays
      await Promise.race([x.endSegment?.() ?? Promise.resolve(), new Promise((res) => window.setTimeout(res, 6000))])
      await new Promise((res) => window.setTimeout(res, 300))
      // keep the 'finishing' animation until the accurate text of the last sentence has arrived (the largest model can take a while)
      const t0 = Date.now(); while (Date.now() - t0 < 30000 && x.inflight_n > 0 && !x.muted) await new Promise((res) => window.setTimeout(res, 150))
    }
    cleanup()
  }, [cleanup])
  const stopRef = useRef(stop); stopRef.current = stop

  /** Stop without delivering any more text (used when the message is sent mid-dictation). */
  const cancel = useCallback(() => { s.current.muted = true; s.current.running = false; try { s.current.rec?.abort?.() } catch { /* ignore */ } cleanup() }, [cleanup])

  /** While "finishing": stop waiting and keep the text that is already there. */
  const skip = useCallback(() => { s.current.muted = true; cleanup() }, [cleanup])

  return { phase, active: phase !== 'idle', engine, seconds, working: pending > 0, error, analyser, start, stop, cancel, skip }
}
