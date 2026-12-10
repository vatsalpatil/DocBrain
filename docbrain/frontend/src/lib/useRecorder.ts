import { useCallback, useRef, useState } from 'react'

/** Microphone recording via MediaRecorder. start() begins; stop() resolves with the recorded Blob. */
export function useRecorder() {
  const [recording, setRecording] = useState(false)
  const [seconds, setSeconds] = useState(0)
  const rec = useRef<MediaRecorder | null>(null)
  const chunks = useRef<Blob[]>([])
  const timer = useRef<number | undefined>(undefined)

  const start = useCallback(async () => {
    if (!navigator.mediaDevices?.getUserMedia) throw new Error('This browser cannot record audio.')
    let stream: MediaStream
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }) }
    catch { throw new Error('Microphone unavailable or permission denied.') }
    chunks.current = []
    const r = new MediaRecorder(stream)
    r.ondataavailable = (e) => e.data.size && chunks.current.push(e.data)
    r.start()
    rec.current = r
    setSeconds(0); setRecording(true)
    timer.current = window.setInterval(() => setSeconds((s) => s + 1), 1000)
  }, [])

  const stop = useCallback(() => new Promise<Blob>((resolve) => {
    const r = rec.current
    if (!r) return resolve(new Blob())
    r.onstop = () => {
      r.stream.getTracks().forEach((t) => t.stop())
      window.clearInterval(timer.current)
      setRecording(false)
      resolve(new Blob(chunks.current, { type: r.mimeType }))
    }
    r.stop()
  }), [])

  return { recording, seconds, start, stop }
}
