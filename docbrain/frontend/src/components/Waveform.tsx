import { useEffect, useRef } from 'react'

/** Scrolling voice-level bars (newest on the right), like a voice-message recorder. Gentle idle dots when there is no signal. */
export function Waveform({ analyser, bars = 36, className }: { analyser: AnalyserNode | null; bars?: number; className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const c = ref.current; if (!c) return
    const g = c.getContext('2d'); if (!g) return
    const cs = getComputedStyle(document.documentElement)
    const c1 = cs.getPropertyValue('--color-primary').trim() || '#7c6cf6', c2 = cs.getPropertyValue('--color-accent').trim() || '#22d3ee'
    const dpr = window.devicePixelRatio || 1
    c.width = c.clientWidth * dpr; c.height = c.clientHeight * dpr
    const buf = new Uint8Array(analyser?.fftSize ?? 128)
    const levels: number[] = new Array(bars).fill(0)
    let raf = 0, last = 0, smooth = 0
    const draw = (now: number) => {
      if (analyser) {
        analyser.getByteTimeDomainData(buf)
        let sum = 0
        for (let i = 0; i < buf.length; i++) { const v = (buf[i] - 128) / 128; sum += v * v }
        const rms = Math.sqrt(sum / buf.length)
        smooth = Math.max(rms * 5, smooth * 0.8)  // quick attack, slow release
        if (now - last > 55) { levels.push(Math.min(1, smooth)); levels.shift(); last = now }
      }
      const w = c.width, h = c.height, gap = 3 * dpr, bw = (w - gap * (bars - 1)) / bars
      g.clearRect(0, 0, w, h)
      const grad = g.createLinearGradient(0, 0, w, 0); grad.addColorStop(0, c1); grad.addColorStop(1, c2); g.fillStyle = grad
      for (let i = 0; i < bars; i++) {
        const bh = Math.max(3 * dpr, levels[i] * h)
        g.globalAlpha = 0.35 + 0.65 * (i / (bars - 1))
        g.beginPath(); g.roundRect(i * (bw + gap), (h - bh) / 2, bw, bh, bw / 2); g.fill()
      }
      g.globalAlpha = 1
      raf = requestAnimationFrame(draw)
    }
    raf = requestAnimationFrame(draw)
    return () => cancelAnimationFrame(raf)
  }, [analyser, bars])
  return <canvas ref={ref} aria-hidden="true" className={className ?? 'h-8 w-full'} />
}
