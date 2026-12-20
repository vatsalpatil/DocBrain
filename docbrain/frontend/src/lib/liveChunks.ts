/** Cuts a live microphone stream into sentences at the pauses, so each sentence can be converted to text while the person is still speaking. */

/** Raw microphone samples (any sample rate) -> a 16 kHz mono WAV file, the format the speech models read. */
export function toWav16k(parts: Float32Array[], rate: number): Blob {
  let n = 0
  for (const p of parts) n += p.length
  const all = new Float32Array(n); let o = 0
  for (const p of parts) { all.set(p, o); o += p.length }
  const ratio = rate / 16000, m = Math.max(1, Math.floor(n / ratio)), pcm = new Int16Array(m)
  for (let i = 0; i < m; i++) {                       // average the samples that fall into each 16 kHz step (a simple low-pass, so no whistling)
    const a = Math.floor(i * ratio), b = Math.max(a + 1, Math.min(n, Math.floor((i + 1) * ratio)))
    let sum = 0
    for (let k = a; k < b; k++) sum += all[k]
    pcm[i] = Math.max(-1, Math.min(1, sum / (b - a))) * 32767
  }
  const buf = new ArrayBuffer(44 + m * 2), v = new DataView(buf)
  const str = (off: number, t: string) => { for (let i = 0; i < t.length; i++) v.setUint8(off + i, t.charCodeAt(i)) }
  str(0, 'RIFF'); v.setUint32(4, 36 + m * 2, true); str(8, 'WAVE'); str(12, 'fmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true)
  v.setUint32(24, 16000, true); v.setUint32(28, 32000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); str(36, 'data'); v.setUint32(40, m * 2, true)
  new Int16Array(buf, 44).set(pcm)
  return new Blob([buf], { type: 'audio/wav' })
}

export class Segmenter {
  buf: Float32Array[] = []
  lev: number[] = []         // the loudness of each buffered frame
  n = 0
  heard = false          // speech seen in the current piece
  quiet = 0              // samples of silence since the last speech
  floor = 0              // the room's background level
  readonly everything: Float32Array[] = []
  total = 0
  rate: number; onCut: (pcm: Float32Array[], seconds: number) => void; pause: number; longest: number
  constructor(rate: number, onCut: (pcm: Float32Array[], seconds: number) => void, pause = 0.6, longest = 9) { this.rate = rate; this.onCut = onCut; this.pause = pause; this.longest = longest }

  push(frame: Float32Array) {
    let e = 0
    for (let i = 0; i < frame.length; i++) e += frame[i] * frame[i]
    const rms = Math.sqrt(e / Math.max(1, frame.length))
    this.floor = this.floor === 0 ? rms : Math.min(rms, this.floor * 1.01 + 1e-5)
    const speech = rms > Math.max(0.012, this.floor * 3)
    this.everything.push(frame); this.total += frame.length
    this.buf.push(frame); this.lev.push(rms); this.n += frame.length
    if (speech) { this.heard = true; this.quiet = 0 } else this.quiet += frame.length
    if (!this.heard) {                                        // before the first word keep only a short lead-in
      while (this.n > this.rate * 0.4 && this.buf.length > 1) { this.n -= this.buf.shift()!.length; this.lev.shift() }
      return
    }
    const secs = this.n / this.rate
    if (this.quiet >= this.pause * this.rate && secs >= 1.2) this.cut()
    else if (secs >= this.longest) this.cutAtQuietest()
  }

  /** A very long stretch without a real pause: cut at the quietest moment of the last few seconds (a gap between two words), never in the middle of a word. */
  cutAtQuietest() {
    const from = Math.max(1, this.buf.length - Math.round((this.rate * 2.5) / 4096))
    let at = this.buf.length - 1
    for (let i = from; i < this.buf.length - 1; i++) if (this.lev[i] < this.lev[at]) at = i
    const head = this.buf.slice(0, at + 1), tail = this.buf.slice(at + 1), tailLev = this.lev.slice(at + 1)
    const secs = head.reduce((a, f) => a + f.length, 0) / this.rate
    this.buf = tail; this.lev = tailLev; this.n = tail.reduce((a, f) => a + f.length, 0); this.quiet = 0
    this.onCut(head, secs)
  }

  cut() {
    if (!this.heard || !this.n) return
    const pcm = this.buf, secs = this.n / this.rate
    this.buf = []; this.lev = []; this.n = 0; this.heard = false; this.quiet = 0
    this.onCut(pcm, secs)
  }

  /** The person pressed Done: whatever speech is left is sent. */
  flush() { this.cut() }
  get seconds() { return this.total / this.rate }
}
