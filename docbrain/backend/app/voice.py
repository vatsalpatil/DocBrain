"""Voice analysis: what was said (any language, Hindi and Gujarati included) and how it was said.

Pipeline for one recording
  1. Whisper transcribes it with timestamps (language detected or chosen).
  2. Gujarati: Whisper writes Gujarati words in Devanagari letters, so they are converted to Gujarati script (the two scripts line up letter for letter).
  3. English translation: by the AI model when a key is set (it also tidies the spelling), otherwise by Whisper's own translate task.
  4. Tone: pitch, loudness, pace and pauses are measured from the audio itself, per segment, against the speaker's own average.
  5. Sentiment of the words (from the English text), fused with the tone into one emotion per segment, plus a "tone vs words" check.
  6. A short summary, key points and action items (AI model when a key is set).

The tone part is an estimate from acoustics (not a clinical or lie-detector measure) and it says so in the report.
"""
import json
import math
import os
import re
import subprocess
import threading
import time
import uuid
from typing import Callable

import numpy as np

from . import ai, live_stt, settings

SR = 16000
LANG_NAMES = {"en": "English", "hi": "Hindi", "gu": "Gujarati", "mr": "Marathi", "bn": "Bengali", "ta": "Tamil", "te": "Telugu", "kn": "Kannada", "ml": "Malayalam",
              "pa": "Punjabi", "ur": "Urdu", "ne": "Nepali", "sa": "Sanskrit", "es": "Spanish", "fr": "French", "de": "German", "ar": "Arabic", "zh": "Chinese", "ja": "Japanese"}
EMOTIONS = {"Excited": "😄", "Positive": "🙂", "Calm": "😌", "Neutral": "😐", "Negative": "🙁", "Sad": "😔", "Tense": "😠"}


# ---------------- scripts ----------------
def dev_to_gujarati(text: str) -> str:
    """Devanagari -> Gujarati script. The Unicode blocks are parallel (offset 0x180), so letters, vowel signs, virama and digits map one to one."""
    import unicodedata
    out = []
    for ch in text:
        o = ord(ch)
        if 0x0964 <= o <= 0x0965:
            out.append(".")
        elif 0x0900 <= o <= 0x097F:
            t = chr(o + 0x180)
            try:
                unicodedata.name(t)
                out.append(t)
            except ValueError:  # letter that Gujarati does not have
                out.append(ch)
        else:
            out.append(ch)
    return "".join(out)


def script_counts(text: str) -> dict:
    return {"devanagari": sum("ऀ" <= c <= "ॿ" for c in text), "gujarati": sum("઀" <= c <= "૿" for c in text), "latin": sum(c.isascii() and c.isalpha() for c in text)}


def fix_script(text: str, lang: str) -> str:
    """Whisper renders Gujarati speech in Devanagari letters; give the person Gujarati script."""
    if lang == "gu":
        c = script_counts(text)
        if c["devanagari"] > c["gujarati"]:
            return dev_to_gujarati(text)
    return text


# ---------------- audio features ----------------
def decode(path: str) -> np.ndarray:
    """Any audio or video file -> mono float32 samples at 16 kHz (ffmpeg in a child process; PyAV in-process can crash on Windows)."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, timeout=600)
    if r.returncode or not r.stdout:
        raise RuntimeError("Could not read the audio: " + r.stderr.decode("utf-8", "replace")[-200:])
    return np.frombuffer(r.stdout, dtype=np.float32).copy()


def _frames(x: np.ndarray, size: int = 640, hop: int = 320) -> np.ndarray:
    if len(x) < size:
        x = np.pad(x, (0, size - len(x)))
    n = 1 + (len(x) - size) // hop
    idx = np.arange(size)[None, :] + hop * np.arange(n)[:, None]
    return x[idx]


def segment_features(x: np.ndarray, words: int) -> dict:
    """Pitch (F0), loudness, brightness, pace and pauses of one stretch of speech."""
    dur = len(x) / SR
    base = {"duration": round(dur, 2), "f0_mean": None, "f0_std_st": None, "rms_db": -80.0, "rms_std_db": 0.0, "centroid": 0.0, "voiced_ratio": 0.0,
            "rate": round(words / dur, 2) if dur > 0 else 0.0}
    if len(x) < 1600:
        return base
    fr = _frames(x - np.mean(x))
    rms = np.sqrt((fr ** 2).mean(axis=1) + 1e-12)
    db = 20 * np.log10(rms + 1e-9)
    thr = max(np.percentile(db, 90) - 28, -62)       # frames well below the loudest speech count as pauses
    loud = db > thr
    base["rms_db"] = round(float(np.percentile(db[loud], 75)) if loud.any() else float(db.max()), 2)
    base["rms_std_db"] = round(float(db[loud].std()) if loud.sum() > 2 else 0.0, 2)
    win = np.hanning(fr.shape[1]); spec = np.abs(np.fft.rfft(fr * win, axis=1))
    freqs = np.fft.rfftfreq(fr.shape[1], 1 / SR)
    cen = (spec * freqs).sum(axis=1) / (spec.sum(axis=1) + 1e-9)
    base["centroid"] = round(float(cen[loud].mean()) if loud.any() else 0.0, 1)
    # F0 by autocorrelation on the loud frames (70-400 Hz)
    lo, hi = int(SR / 400), int(SR / 70)
    f0s = []
    for i in np.where(loud)[0]:
        f = fr[i] * win
        ac = np.fft.irfft(np.abs(np.fft.rfft(f, 2048)) ** 2)[: hi + 1]
        if ac[0] <= 0:
            continue
        seg = ac[lo:hi + 1]
        k = int(seg.argmax())
        if seg[k] / ac[0] > 0.32:                      # clearly periodic = voiced
            f0s.append(SR / (lo + k))
    base["voiced_ratio"] = round(len(f0s) / max(1, len(fr)), 3)
    if len(f0s) >= 5:
        f0 = np.array(f0s); st = 12 * np.log2(f0 / np.median(f0))
        base["f0_mean"] = round(float(np.median(f0)), 1)
        base["f0_std_st"] = round(float(st.std()), 2)
    return base


def _z(v: float | None, vals: list, fallback: float = 0.0) -> float:
    arr = [a for a in vals if a is not None]
    if v is None or len(arr) < 3:
        return fallback
    sd = float(np.std(arr))
    return float(np.clip((v - float(np.mean(arr))) / (sd if sd > 1e-6 else 1.0), -2.5, 2.5))


def tone_scores(f: dict, allf: list[dict]) -> tuple[float, float]:
    """(arousal, acoustic valence) in -1..1 for one segment.
    Arousal = how energetic the voice is: loudness, pace and pitch movement. With enough speech it is measured against the speaker's own average
    (so a naturally loud or fast talker is not always 'excited'); with a short clip it uses everyday anchors instead.
    Valence from the voice alone is weak (higher, livelier pitch leans pleasant; low, heavy and loud leans tense), so it is only used with enough speech."""
    pool = lambda k: [a[k] for a in allf]
    abs_en = float(np.clip((f["rms_db"] + 19) / 8, -1, 1))
    abs_var = float(np.clip(((f["f0_std_st"] if f["f0_std_st"] is not None else 3.8) - 3.8) / 2.5, -1, 1))
    abs_rate = float(np.clip((f["rate"] - 2.3) / 1.0, -1, 1))
    arousal_abs = 0.4 * abs_en + 0.2 * abs_var + 0.4 * abs_rate
    many = len(allf) >= 4
    if not many:
        return float(np.clip(arousal_abs, -1, 1)), 0.0
    z_en, z_f0, z_var, z_rate, z_cen = (_z(f["rms_db"], pool("rms_db")), _z(f["f0_mean"], pool("f0_mean")), _z(f["f0_std_st"], pool("f0_std_st")),
                                        _z(f["rate"], pool("rate")), _z(f["centroid"], pool("centroid")))
    arousal_rel = (0.36 * z_en + 0.22 * z_f0 + 0.18 * z_var + 0.24 * z_rate) / 1.5
    arousal = 0.65 * arousal_rel + 0.35 * arousal_abs
    valence = 0.5 * z_f0 / 1.5 + 0.3 * z_var / 1.5 + 0.2 * z_cen / 1.5 - 0.3 * max(0.0, z_en - 0.5) * (1.0 if z_f0 < 0 else 0.0)
    return float(np.clip(arousal, -1, 1)), float(np.clip(valence, -1, 1))


def emotion_of(arousal: float, valence: float) -> tuple[str, float]:
    """Label and confidence from arousal (energy) and valence (pleasantness)."""
    if arousal > 0.3:
        label = "Excited" if valence > 0.12 else "Tense" if valence < -0.12 else "Excited"
    elif arousal < -0.28:
        label = "Sad" if valence < -0.1 else "Calm"
    else:
        label = "Positive" if valence > 0.3 else "Negative" if valence < -0.3 else "Neutral"
    return label, round(float(min(1.0, 0.45 + 0.55 * math.hypot(arousal, valence) / 1.2)), 2)


# ---------------- words: sentiment ----------------
_POS = set("good great excellent happy glad love wonderful amazing awesome fantastic best nice pleased positive success successful thank thanks enjoy perfect improved improve better delighted proud excited yes congratulations beautiful brilliant".split())
_NEG = set("bad worst sad angry hate terrible awful poor disappointed disappointing unfortunately sorry problem problems fail failed failure wrong never no not cannot lost loss difficult worried worry afraid upset regret pain complaint broken delay delayed slow".split())


def lexicon_sentiment(text: str) -> float:
    w = re.findall(r"[a-z']+", text.lower())
    if not w:
        return 0.0
    p, n = sum(x in _POS for x in w), sum(x in _NEG for x in w)
    return float(np.clip((p - n) / math.sqrt(len(w)) * 1.5, -1, 1))


def _json_from(text: str):
    m = re.search(r"\{.*\}|\[.*\]", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except ValueError:
        return None


def polish_chunk(texts: list[str], lang: str, translate: bool) -> list[dict] | None:
    """One batch (up to 20 segments) -> per segment {native, en, sentiment}, from the AI model. None when it gave nothing usable."""
    name = LANG_NAMES.get(lang, lang)
    want_native = lang not in ("en", "") and lang is not None
    sys_p = (f"You are a careful {name} speech-transcript editor and translator. The input is a JSON list of speech-recognition segments"
             + (f" in {name}; spelling is often phonetic and wrong. " if want_native else ". ")
             + ("Fix the spelling of each segment in correct " + name + " script without adding or removing meaning. " if want_native else "")
             + ("Also translate each segment into natural English. " if translate or not want_native else "")
             + "Also give a sentiment score of the MEANING of the words from -1 (very negative) to 1 (very positive). "
             + 'Reply with JSON only: {"segments":[{"i":0,"native":"...","en":"...","sentiment":0.0}]}')
    txt = ai.complete(sys_p, json.dumps([{"i": j, "text": t} for j, t in enumerate(texts)], ensure_ascii=False), max_tokens=2400)
    data = _json_from(txt) if txt else None
    got = {d.get("i"): d for d in data.get("segments", []) if isinstance(d, dict)} if isinstance(data, dict) else {}
    return [got.get(j, {}) for j in range(len(texts))] if got else None


def ai_polish(segs: list[dict], lang: str, translate: bool) -> list[dict] | None:
    """All segments, chunks of 20 sent at the same time. None if there is no key or no usable reply."""
    if not settings.api_key():
        return None
    from concurrent.futures import ThreadPoolExecutor
    chunks = [segs[i:i + 20] for i in range(0, len(segs), 20)]
    with ThreadPoolExecutor(max_workers=min(3, len(chunks))) as ex:
        parts = list(ex.map(lambda c: polish_chunk([x["text"] for x in c], lang, translate), chunks))
    if all(p is None for p in parts):
        return None
    return [d for chunk, p in zip(chunks, parts) for d in (p if p is not None else [{} for _ in chunk])]


def ai_summary(en_text: str, lang_name: str) -> dict | None:
    if not settings.api_key() or len(en_text.strip()) < 20:
        return None
    sys_p = ("You analyse a spoken recording from its English transcript. Reply with JSON only: "
             '{"summary":"2-3 sentences","key_points":["..."],"action_items":["..."],"topics":["..."],"overall_sentiment":"positive|neutral|negative|mixed"}. '
             "Use only what is in the transcript; use empty lists when there is nothing.")
    d = _json_from(ai.complete(sys_p, en_text[:6000], max_tokens=700) or "")
    return d if isinstance(d, dict) else None


def extractive_summary(en_text: str) -> dict:
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", en_text) if len(s.strip()) > 12]
    return {"summary": " ".join(sents[:3]) if sents else en_text[:300], "key_points": sents[:4], "action_items": [], "topics": [], "overall_sentiment": None}


# ---------------- the report ----------------
def mmss(t: float) -> str:
    return f"{int(t // 60):02d}:{int(t % 60):02d}"


def pick_model(language: str | None, accuracy: str) -> str:
    """Speech model for a job: the large one on request, the small multilingual one by default, and the quick base model for plain English."""
    if accuracy == "accurate":
        return os.getenv("WHISPER_MODEL_ACCURATE", "medium")
    if language == "en":
        return os.getenv("WHISPER_MODEL", "base")
    return os.getenv("WHISPER_MODEL_MULTI", "small")


def build_report(path: str, name: str, *, language: str | None = None, accuracy: str = "fast", translate: bool = True,
                 progress: Callable[..., None] | None = None) -> dict:
    prog = progress or (lambda *a, **k: None)
    lang_arg = None if language in (None, "", "auto") else language
    model = pick_model(lang_arg, accuracy)

    prog(0.01, "Reading the audio")
    samples = decode(path)
    total = len(samples) / SR
    if total < 0.3:
        raise RuntimeError("That recording is too short.")
    prog(0.04, "Preparing the speech model", duration=round(total, 1), model=model)

    from concurrent.futures import ThreadPoolExecutor
    ai_on = bool(settings.api_key())
    pool = ThreadPoolExecutor(max_workers=3)
    seen: list[dict] = []                      # segments as Whisper produces them
    early: list[tuple[int, int, object]] = []  # (first, count, future): batches already being tidied by the AI model while Whisper keeps going
    sent = [0]
    live_lang = [lang_arg]
    partial: list[dict] = []

    def send(final: bool = False):
        while ai_on and live_lang[0] and (len(seen) - sent[0] >= 12 or (final and len(seen) > sent[0])):
            chunk = seen[sent[0]:sent[0] + 20]
            texts = [fix_script(c["text"], live_lang[0]) for c in chunk]
            early.append((sent[0], len(chunk), pool.submit(polish_chunk, texts, live_lang[0], translate)))
            sent[0] += len(chunk)

    def on_event(m: dict):
        st = m.get("stage")
        if st == "download":
            prog(0.04 + 0.26 * m["progress"], f"Downloading the speech model, one time only ({m['mb']} of {m['total_mb']} MB)", download=True)
        elif st == "load":
            prog(0.31, "Loading the speech model")
        elif st == "transcribe":
            if m.get("language"):
                live_lang[0] = live_lang[0] or m["language"]
            if m.get("segment") and m["segment"]["text"].strip():
                partial.append(m["segment"]); seen.append(m["segment"]); send()
            prog(0.33 + 0.37 * m["progress"], "Transcribing", partial=list(partial[-40:]))

    res = live_stt.analyze(path, language=lang_arg, model=model, on_event=on_event, vad=True)
    lang = res.get("language") or lang_arg or "en"
    segs = [s for s in res.get("segments", []) if s["text"].strip()] or ([{"start": 0.0, "end": round(total, 2), "text": res.get("text", "").strip()}] if res.get("text", "").strip() else [])
    if not segs:
        raise RuntimeError("No speech was found in that recording.")
    for s in segs:
        s["text"] = fix_script(s["text"], lang)
    words = lambda t: max(1, len(t.split()))
    n_words = [words(s["text"]) for s in segs]            # pace comes from what Whisper heard, before any spelling clean-up

    non_en = lang != "en"
    prog(0.72, "Translating and checking the wording, and measuring the voice" if non_en else "Reading the meaning of the words, and measuring the voice")
    from concurrent.futures import ThreadPoolExecutor
    def measure():
        out = []
        for s, nw in zip(segs, n_words):
            a, b = int(s["start"] * SR), max(int(s["end"] * SR), int(s["start"] * SR) + 1)
            out.append(segment_features(samples[a:b], nw))
        return out
    with ThreadPoolExecutor(max_workers=2) as ex:        # the AI model (network) and the audio measurements (CPU) run at the same time
        f_feats = ex.submit(measure)
        polished = None
        if early or ai_on:
            send(final=True)
            if sent[0] == len(segs) and early:        # the batches started during transcription cover everything
                parts = [(a, n, f.result()) for a, n, f in early]
                if all(p is not None for _, _, p in parts):
                    polished = [d for _, _, p in sorted(parts, key=lambda x: x[0]) for d in p]
            if polished is None and ai_on:
                polished = ai_polish(segs, lang, translate)
        feats = f_feats.result()
    engine = "ai" if polished else None
    if polished:
        for s, p in zip(segs, polished):
            if non_en and p.get("native"):
                s["text"] = fix_script(str(p["native"]), lang)
            s["en"] = str(p.get("en") or (s["text"] if not non_en else "")).strip()
            s["text_sentiment"] = float(np.clip(float(p.get("sentiment", 0) or 0), -1, 1)) if p.get("sentiment") is not None else None
    if non_en and translate and not all(s.get("en") for s in segs):      # no AI key (or it failed): Whisper translates to English itself
        prog(0.8, "Translating to English")
        tr = live_stt.analyze(path, language=lang, task="translate", model=model)
        tsegs = tr.get("segments", [])
        for s in segs:
            if s.get("en"):
                continue
            mid = (s["start"] + s["end"]) / 2
            hit = [t["text"] for t in tsegs if t["start"] - 0.4 <= mid <= t["end"] + 0.4]
            s["en"] = " ".join(hit).strip()
        engine = engine or "whisper"
    for s in segs:
        s.setdefault("en", s["text"] if not non_en else "")
        if s.get("text_sentiment") is None:
            s["text_sentiment"] = round(lexicon_sentiment(s["en"]), 2) if s["en"] else 0.0

    prog(0.88, "Working out the emotion of each sentence")
    for s, f in zip(segs, feats):
        ar, va = tone_scores(f, feats)
        ts = s["text_sentiment"]
        val = float(np.clip(0.55 * ts + 0.45 * va, -1, 1)) if abs(ts) > 0.02 else float(np.clip(0.75 * va, -1, 1))
        label, conf = emotion_of(ar, val)
        s.update(features=f, arousal=round(ar, 2), valence_tone=round(va, 2), valence=round(val, 2), emotion=label, confidence=conf, emoji=EMOTIONS[label])
        s["start"], s["end"] = float(s["start"]), float(s["end"])

    # tone versus words: the voice says one thing, the words another
    flags = []
    for i, s in enumerate(segs):
        ts, vt, ar = s["text_sentiment"], s["valence_tone"], s["arousal"]
        tone = None
        if abs(ts) >= 0.4 and abs(vt) >= 0.3 and (ts > 0) != (vt > 0):
            tone = "upbeat" if vt > 0 else "strained or low"
        elif ts >= 0.4 and ar <= -0.4 and vt <= 0.05:
            tone = "low and flat"                       # cheerful or reassuring words, said in a heavy, quiet voice
        elif ts <= -0.4 and ar >= 0.45 and vt >= -0.05:
            tone = "lively"                              # bad news delivered with energy
        if tone:
            flags.append({"index": i, "time": mmss(s["start"]), "words": "positive" if ts > 0 else "negative", "tone": tone, "text": (s["en"] or s["text"])[:120]})

    prog(0.93, "Writing the summary")
    en_all = " ".join(s["en"] for s in segs if s["en"]).strip()
    info = ai_summary(en_all, LANG_NAMES.get(lang, lang)) if en_all else None
    summary = info or extractive_summary(en_all or " ".join(s["text"] for s in segs))

    counts: dict[str, float] = {}
    for s in segs:
        counts[s["emotion"]] = counts.get(s["emotion"], 0) + max(0.2, s["end"] - s["start"])
    tot = sum(counts.values()) or 1
    dist = [{"emotion": k, "emoji": EMOTIONS[k], "share": round(v / tot, 3)} for k, v in sorted(counts.items(), key=lambda kv: -kv[1])]
    speech = sum(s["end"] - s["start"] for s in segs)
    f0s = [f["f0_mean"] for f in feats if f["f0_mean"]]
    wpm = round(60 * sum(n_words) / max(speech, 0.1))
    mean_val = float(np.mean([s["valence"] for s in segs]))
    mean_ar = float(np.mean([s["arousal"] for s in segs]))
    overall, oconf = emotion_of(mean_ar, mean_val)
    half = max(1, len(segs) // 2)
    trend = float(np.mean([s["arousal"] for s in segs[half:]]) - np.mean([s["arousal"] for s in segs[:half]])) if len(segs) >= 2 else 0.0
    prog(1.0, "Done")
    rep = {
        "name": name, "language": lang, "language_name": LANG_NAMES.get(lang, lang), "language_probability": res.get("language_probability"),
        "duration": round(total, 1), "model": model, "translation_engine": engine if non_en else None, "ai_used": engine == "ai" or bool(info),
        "overall": {"emotion": overall, "emoji": EMOTIONS[overall], "confidence": oconf, "arousal": round(mean_ar, 2), "valence": round(mean_val, 2),
                    "sentiment": summary.get("overall_sentiment") or ("positive" if mean_val > 0.2 else "negative" if mean_val < -0.2 else "neutral"),
                    "energy_trend": "rising" if trend > 0.2 else "falling" if trend < -0.2 else "steady"},
        "stats": {"speech_seconds": round(speech, 1), "pause_seconds": round(max(0.0, total - speech), 1), "words_per_minute": wpm,
                  "pitch_hz": round(float(np.median(f0s))) if f0s else None, "pitch_variation_semitones": round(float(np.mean([f["f0_std_st"] for f in feats if f["f0_std_st"]] or [0])), 1),
                  "loudness_db": round(float(np.mean([f["rms_db"] for f in feats])), 1), "segments": len(segs)},
        "distribution": dist, "mismatches": flags,
        "summary": summary.get("summary", ""), "key_points": summary.get("key_points", []), "action_items": summary.get("action_items", []), "topics": summary.get("topics", []),
        "segments": [{"start": s["start"], "end": s["end"], "text": s["text"], "en": s["en"], "emotion": s["emotion"], "emoji": s["emoji"], "confidence": s["confidence"],
                      "arousal": s["arousal"], "valence": s["valence"], "valence_tone": s["valence_tone"], "text_sentiment": round(s["text_sentiment"], 2)} for s in segs],
        "note": "Tone is estimated from pitch, loudness, pace and pauses compared with this speaker's own average, then combined with the sentiment of the words. It is a guide, not a clinical measure.",
    }
    rep["markdown"] = report_markdown(rep)
    return rep


def report_markdown(r: dict) -> str:
    """The report as text, used for the searchable library copy and for exports."""
    L = [f"# Voice report: {r['name']}", "", f"- Language: {r['language_name']}" + (f" (detected, {int((r.get('language_probability') or 0) * 100)}% sure)" if r.get("language_probability") else ""),
         f"- Length: {r['duration']} s, speech {r['stats']['speech_seconds']} s, pauses {r['stats']['pause_seconds']} s, about {r['stats']['words_per_minute']} words per minute",
         f"- Overall tone: {r['overall']['emotion']} ({r['overall']['energy_trend']} energy), sentiment of the words: {r['overall']['sentiment']}", ""]
    if r.get("summary"):
        L += ["## Summary", r["summary"], ""]
    for title, key in (("Key points", "key_points"), ("Action items", "action_items")):
        if r.get(key):
            L += [f"## {title}"] + [f"- {x}" for x in r[key]] + [""]
    L += [f"## Transcript ({r['language_name']})"] + [f"[{mmss(s['start'])}] {s['text']}" for s in r["segments"]] + [""]
    if r["language"] != "en":
        L += ["## English translation"] + [f"[{mmss(s['start'])}] {s['en']}" for s in r["segments"] if s["en"]] + [""]
    L += ["## Tone of voice, segment by segment"] + [f"[{mmss(s['start'])}] {s['emotion']} ({int(s['confidence'] * 100)}%): {s['en'] or s['text']}" for s in r["segments"]] + [""]
    if r["mismatches"]:
        L += ["## Tone and words disagree"] + [f"- {m['time']}: the words are {m['words']} but the voice sounds {m['tone']}: {m['text']}" for m in r["mismatches"]] + [""]
    L += [r["note"]]
    return "\n".join(L)


# ---------------- background jobs ----------------
JOBS: dict[str, dict] = {}
_jl = threading.Lock()


def start_job(path: str, name: str, *, language=None, accuracy="fast", translate=True, on_done: Callable[[dict], dict] | None = None, cleanup: str | None = None) -> str:
    jid = uuid.uuid4().hex[:12]
    with _jl:
        for k in [k for k, j in JOBS.items() if time.time() - j["created"] > 7200]:
            JOBS.pop(k, None)
        JOBS[jid] = {"status": "running", "progress": 0.0, "stage": "Starting", "created": time.time(), "name": name, "started": time.time()}

    def run():
        j = JOBS[jid]
        try:
            rep = build_report(path, name, language=language, accuracy=accuracy, translate=translate,
                               progress=lambda p, st, **ex: j.update(progress=max(j.get("progress", 0.0), round(p, 3)), stage=st, **ex))
            if on_done:
                rep = on_done(rep) or rep
            j.update(status="done", report=rep, progress=1.0, stage="Done")
        except Exception as e:
            j.update(status="error", error=str(e)[:300] or type(e).__name__)
        finally:
            if cleanup:
                try: os.unlink(cleanup)
                except OSError: pass
    threading.Thread(target=run, daemon=True).start()
    return jid
