"""Original soft ambient background track (synthesised here, so there is nothing to license): warm pads, a quiet bass and sparse bell notes
over a slow four-chord loop (Cmaj9 - Am9 - Fmaj9 - G6/9), with a long reverb. Writes work/music.wav. Usage: python make_music.py [seconds]"""
import os, sys, wave
import numpy as np

SR = 44100
D = float(sys.argv[1]) if len(sys.argv) > 1 else 212.0
rng = np.random.default_rng(7)
N = int(D * SR)
t_all = np.arange(N) / SR
nf = lambda m: 440.0 * 2 ** ((m - 69) / 12)          # midi note -> Hz
BEAT = 60 / 62                                        # slow, about 62 bpm
CHORD = BEAT * 8                                      # one chord every 8 beats
PROG = [([48, 52, 55, 59, 62], 36, [72, 76, 79, 83, 86]),   # Cmaj9
        ([45, 48, 52, 55, 59], 33, [69, 72, 76, 79, 83]),   # Am9
        ([41, 45, 48, 52, 55], 29, [65, 69, 72, 76, 79]),   # Fmaj9
        ([43, 47, 50, 52, 57], 31, [67, 71, 74, 76, 81])]   # G6/9

pad = np.zeros((2, N)); bells = np.zeros((2, N)); bass = np.zeros(N)

def env(n, a, r):
    e = np.ones(n); na, nr = min(n, int(a * SR)), min(n, int(r * SR))
    e[:na] = np.linspace(0, 1, na) ** 1.5; e[n - nr:] *= np.linspace(1, 0, nr) ** 1.5
    return e

ci = 0; start = 0.0
while start < D:
    notes, root, hi = PROG[ci % 4]
    length = CHORD + 2.5                                           # overlap into the next chord
    n = min(int(length * SR), N - int(start * SR)); s0 = int(start * SR)
    if n <= 0: break
    t = np.arange(n) / SR
    for k, m in enumerate(notes):
        f = nf(m); pan = 0.25 + 0.5 * (k / (len(notes) - 1))
        for det in (-0.12, 0.0, 0.12):                             # gentle chorus
            vib = 1 + 0.0016 * np.sin(2 * np.pi * (0.22 + 0.05 * k) * t + k)
            ph = 2 * np.pi * f * (1 + det * 0.01) * t * vib
            w = np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.12 * np.sin(3 * ph)
            w *= env(n, 2.2, 2.6) * 0.045
            pad[0, s0:s0 + n] += w * (1 - pan); pad[1, s0:s0 + n] += w * pan
    fb = nf(root); bass[s0:s0 + n] += (np.sin(2 * np.pi * fb * t) + 0.2 * np.sin(4 * np.pi * fb * t)) * env(n, 1.5, 2.8) * 0.12
    # sparse bell notes, eighth-note grid
    for step in range(16):
        if rng.random() < 0.55:
            m = hi[int(rng.integers(0, len(hi)))] + (12 if rng.random() < 0.12 else 0)
            tb = start + step * BEAT / 2 + float(rng.uniform(0, 0.03)); b0 = int(tb * SR)
            if b0 >= N - SR: continue
            L = min(int(2.6 * SR), N - b0); tt = np.arange(L) / SR; f = nf(m)
            tone = np.sin(2 * np.pi * f * tt) + 0.28 * np.sin(2 * np.pi * 2.01 * f * tt) * np.exp(-tt * 5) + 0.1 * np.sin(2 * np.pi * 3.99 * f * tt) * np.exp(-tt * 9)
            tone *= np.exp(-tt * 1.9) * np.minimum(1, tt * 400) * float(rng.uniform(0.025, 0.05))
            p = float(rng.uniform(0.15, 0.85)); bells[0, b0:b0 + L] += tone * (1 - p); bells[1, b0:b0 + L] += tone * p
    start += CHORD; ci += 1

def lowpass(x, hz):
    X = np.fft.rfft(x); fr = np.fft.rfftfreq(len(x), 1 / SR); X *= 1 / (1 + (fr / hz) ** 4); return np.fft.irfft(X, len(x))

def reverb(x, secs=2.4, wet=0.4):
    out = np.zeros_like(x); L = int(secs * SR); size = 1 << int(np.ceil(np.log2(N + L)))
    for ch in range(2):
        ir = rng.standard_normal(L) * np.exp(-np.arange(L) / (0.55 * SR)); ir /= np.sqrt((ir ** 2).sum())
        y = np.fft.irfft(np.fft.rfft(x[ch], size) * np.fft.rfft(ir, size), size)[:N]
        out[ch] = x[ch] * (1 - wet) + y * wet
    return out

pad = np.stack([lowpass(pad[0], 1900), lowpass(pad[1], 1900)])
mix = pad + np.stack([bass, bass]) + bells
mix = reverb(mix)
fade = np.minimum(1, t_all / 3.0) * np.minimum(1, (D - t_all) / 5.0)
mix *= fade
mix = np.tanh(mix * 1.4) / 1.4
mix *= 0.6 / np.abs(mix).max()
out = (mix.T * 32767).astype("<i2")
os.makedirs("work", exist_ok=True)
with wave.open("work/music.wav", "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(out.tobytes())
print("work/music.wav", round(D, 1), "s")
