import { useEffect, useRef } from 'react'

/** Live microphone level bars, drawn from an AnalyserNode. Falls back to a gentle idle wave when there is no analyser. */
export function Waveform({ analyser, bars = 28, className }: { analyser: AnalyserNode | null; bars?: number; className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const c = ref.current; if (!c) return
    const g = c.getContext('2d'); if (!g) return
    const cs = getComputedStyle(document.documentElement)
    const c1 = cs.getPropertyValue('--color-primary').trim() || '#7c6cf6', c2 = cs.getPropertyValue('--color-accent').trim() || '#22d3ee'
    const data = new Uint8Array(analyser?.frequencyBinCount ?? 64)
    const dpr = window.devicePixelRatio || 1
    c.width = c.clientWidth * dpr; c.height = c.clientHeight * dpr
    let raf = 0, t = 0
    const draw = () => {
      t += 0.08
      const w = c.width, h = c.height, gap = 3 * dpr, bw = (w - gap * (bars - 1)) / bars
      g.clearRect(0, 0, w, h)
      const grad = g.createLinearGradient(0, 0, w, 0); grad.addColorStop(0, c1); grad.addColorStop(1, c2); g.fillStyle = grad
      if (analyser) analyser.getByteFrequencyData(data)
      for (let i = 0; i < bars; i++) {
        const v = analyser ? data[Math.floor((i / bars) * data.length * 0.7)] / 255 : 0.15 + 0.1 * Math.sin(t + i / 2)
        const bh = Math.max(3 * dpr, v * h * 0.95)
        const x = i * (bw + gap), y = (h - bh) / 2
        g.beginPath(); g.roundRect(x, y, bw, bh, bw / 2); g.fill()
      }
      raf = requestAnimationFrame(draw)
    }
    draw()
    return () => cancelAnimationFrame(raf)
  }, [analyser, bars])
  return <canvas ref={ref} aria-hidden="true" className={className ?? 'h-8 w-full'} />
}
