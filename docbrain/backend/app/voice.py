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
EMOTIONS = {"Angry": "😡", "Excited": "😄", "Positive": "🙂", "Calm": "😌", "Neutral": "😐", "Negative": "🙁", "Sad": "😔", "Tense": "😠"}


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


def condition(x: np.ndarray) -> tuple[np.ndarray, dict]:
    """Make a microphone recording easier for the speech model, and describe how good it was.
    Only the copy given to the speech model is changed (hum below 70 Hz removed, quiet speech raised to a normal level, never clipped);
    the tone of voice is still measured on the untouched samples, because loudness is part of the tone."""
    info = {"level_db": -90.0, "gain_db": 0.0, "clipped_pct": 0.0, "too_quiet": False, "silent": False, "noisy": False, "snr_db": 0.0, "poor": False}
    if len(x) < 1600:
        return x, info
    peak = float(np.abs(x).max())
    info["clipped_pct"] = round(float((np.abs(x) >= 0.985).mean()) * 100, 2)
    if peak < 0.002:                                   # nothing but electrical hiss: the microphone captured no sound at all
        info["silent"] = True
        return x, info
    y = x - float(x.mean())
    # a gentle high-pass (about 70 Hz): removes desk thumps, fan rumble and mains hum that confuse the model
    spec = np.fft.rfft(y); f = np.fft.rfftfreq(len(y), 1 / SR)
    spec *= np.clip((f - 40) / 40, 0, 1)               # 0 below 40 Hz, full above 80 Hz
    y = np.fft.irfft(spec, len(y)).astype(np.float32)
    fr = _frames(y)
    db = 20 * np.log10(np.sqrt((fr ** 2).mean(axis=1) + 1e-12) + 1e-9)
    speech = float(np.percentile(db, 90))              # level of the louder stretches = the speech
    quiet = float(np.percentile(db, 10))               # level of the pauses = the room noise
    info["level_db"] = round(speech, 1)
    info["noisy"] = bool(speech - quiet < 12 and speech > -45)      # speech barely above the background
    info["too_quiet"] = speech < -42
    info["snr_db"] = round(speech - quiet, 1)
    info["poor"] = bool(speech - quiet < 10 or speech < -50)          # too little voice above the room: models then invent words from the noise
    gain = float(np.clip(-20 - speech, 0, 30))         # lift speech to about -20 dB, at most 30 dB
    ypk = float(np.abs(y).max()) + 1e-9
    gain = min(gain, 20 * math.log10(0.95 / ypk))     # never past full scale
    gain = max(0.0, gain)
    info["gain_db"] = round(gain, 1)
    return (y * (10 ** (gain / 20))).astype(np.float32), info


def write_wav(x: np.ndarray, path: str) -> None:
    import wave
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def conditioned_copy(path: str) -> tuple[str, dict]:
    """Write a conditioned 16 kHz wav of any recording to a temp file and return (its path, quality info). The caller deletes the file."""
    import tempfile
    clean, info = condition(decode(path))
    fd, wav = tempfile.mkstemp(suffix=".wav", prefix="docbrain-asr-"); os.close(fd)
    write_wav(clean, wav)
    return wav, info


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
    abs_rate = float(np.clip((f["rate"] - 3.0) / 1.4, -1, 1))        # Hindi, Gujarati and Marathi are spoken at about 3 words a second; English at about 2.3
    arousal_abs = 0.4 * abs_en + 0.2 * abs_var + 0.4 * abs_rate
    many = len(allf) >= 4
    if not many:
        return float(np.clip(0.6 * arousal_abs, -1, 1)), 0.0       # too little speech to compare with the speaker's own average: stay close to neutral
    z_en, z_f0, z_var, z_rate, z_cen = (_z(f["rms_db"], pool("rms_db")), _z(f["f0_mean"], pool("f0_mean")), _z(f["f0_std_st"], pool("f0_std_st")),
                                        _z(f["rate"], pool("rate")), _z(f["centroid"], pool("centroid")))
    arousal_rel = (0.36 * z_en + 0.22 * z_f0 + 0.18 * z_var + 0.24 * z_rate) / 1.5
    arousal = 0.65 * arousal_rel + 0.35 * arousal_abs
    valence = 0.5 * z_f0 / 1.5 + 0.3 * z_var / 1.5 + 0.2 * z_cen / 1.5 - 0.3 * max(0.0, z_en - 0.5) * (1.0 if z_f0 < 0 else 0.0)
    return float(np.clip(arousal, -1, 1)), float(np.clip(valence, -1, 1))


def emotion_of(arousal: float, valence: float, text: float = 0.0) -> tuple[str, float]:
    """Label and confidence from arousal (energy), valence (pleasantness) and the sentiment of the words (-1..1).
    Loud, fast and unpleasant = Angry (Tense when milder); loud and pleasant = Excited; a quiet voice is Calm unless the WORDS are negative: then Sad when very quiet, Negative otherwise.
    The pitch-based pleasantness alone is too weak to call anyone sad."""
    if arousal > 0.3 and text <= -0.4:
        label = "Angry" if arousal > 0.45 else "Tense"        # loud with clearly negative words is never 'Excited', whatever the pitch says
    elif arousal > 0.3:
        if valence < -0.12:
            label = "Angry" if arousal > 0.45 and valence < -0.2 else "Tense"
        else:
            label = "Excited" if (text >= 0.15 or valence > 0.3) else "Neutral"      # lively speech with plain words is not 'excited'
    elif text <= -0.4:
        label = "Sad" if arousal < -0.4 else "Negative"
    elif arousal < -0.28 and text >= 0.4:
        label = "Positive"                                     # quiet but clearly happy words
    elif arousal < -0.28:
        label = "Sad" if (valence < -0.28 and text <= -0.15) else "Calm"
    else:
        label = "Positive" if (valence > 0.3 or text >= 0.4) else "Negative" if valence < -0.3 else "Neutral"
    return label, round(float(min(0.9, 0.45 + 0.45 * math.hypot(arousal, valence) / 1.2)), 2)      # never claims more than 90 percent: tone from audio is an estimate


# ---------------- words: sentiment ----------------
_POS = set("good great excellent happy glad love wonderful amazing awesome fantastic best nice pleased positive success successful thank thanks enjoy perfect improved improve better delighted proud excited yes congratulations beautiful brilliant".split())
_NEG = set("bad worst sad angry hate terrible awful poor disappointed disappointing unfortunately sorry problem problems fail failed failure wrong never no not cannot lost loss difficult worried worry afraid upset regret pain complaint broken delay delayed slow".split())


def lexicon_sentiment(text: str) -> float:
    """Offline word-and-phrase sentiment of English text (see sentiment.py)."""
    from . import sentiment
    return sentiment.score(text)


def _json_from(text: str):
    m = re.search(r"\{.*\}|\[.*\]", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except ValueError:
        return None


def sentiment_chunk(en_texts: list[str], native: list[str] | None = None) -> list[float] | None:
    """Sentiment of the MEANING of each English sentence, -1 (very negative) to 1 (very positive), from the AI model. None when it gives nothing usable.
    It only scores sentences: it never rewrites or translates anything."""
    if not settings.api_key() or not en_texts:
        return None
    sys_p = ("You score the sentiment of sentences from a spoken recording. For each numbered sentence give a score from -1 (very negative: anger, complaint, sadness, problem) "
             "to 1 (very positive: thanks, praise, happiness, good news); 0 is neutral or a plain question or fact. Reply with JSON only: {\"scores\":[0.0, ...]} with exactly one number per sentence, in order.")
    sys_p += " Each sentence may come with its original wording in brackets: trust the original wording when the English translation looks off (idioms and slang get lost in translation)."
    lines = [f"{i + 1}. {t}" + (f"  [original: {native[i]}]" if native and native[i] and native[i] != t else "") for i, t in enumerate(en_texts)]
    txt = ai.complete(sys_p, "\n".join(lines), max_tokens=600, timeout=40, models=3)
    data = _json_from(txt) if txt else None
    sc = data.get("scores") if isinstance(data, dict) else None
    if isinstance(sc, list) and len(sc) == len(en_texts) and all(isinstance(x, (int, float)) for x in sc):
        return [float(np.clip(x, -1, 1)) for x in sc]
    return None


def sentiments(en_texts: list[str], native: list[str] | None = None) -> tuple[list[float], str]:
    """(scores, who made them): the AI model when it answers, else a word-list score on the English translation and on the original words."""
    from . import sentiment as _sent
    lex = []
    for i, t in enumerate(en_texts):
        a = lexicon_sentiment(t)
        b = _sent.native_score(native[i]) if native else 0.0
        lex.append(b if abs(b) > abs(a) and b != 0 else (a + b) / 2 if b != 0 else a)       # the original words win when they show a clearer feeling than the translation
    out: list[float] = []
    for i in range(0, len(en_texts), 25):
        got = sentiment_chunk(en_texts[i:i + 25], native[i:i + 25] if native else None)
        if got is None:
            return [round(x, 2) for x in lex], "words"
        out += got
    # two opinions are better than one: the AI model reads meaning, the word list is steady and cannot be talked into anything.
    # When the original-language words show a clear feeling, that counts half: free AI models often miss idioms and slang in Hindi, Gujarati and Marathi
    final = []
    for i, (a, b) in enumerate(zip(out, lex)):
        base = 0.7 * a + 0.3 * b
        nat = _sent.native_score(native[i]) if native else 0.0
        final.append(round(float(np.clip(0.5 * base + 0.5 * nat if abs(nat) >= 0.3 else base, -1, 1)), 2))
    return final, "ai"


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
_SENT_END = re.compile(r"(?<=[।\.\?!|])\s+")


def split_sentences(segs: list[dict]) -> list[dict]:
    """Whisper often joins several sentences into one segment ("...very upset. No problem, everything is fine"). Mood and meaning can change from one sentence to the next, so give
    every sentence its own line. The time of a segment is shared out by the length of each sentence (close enough to replay and to measure the voice)."""
    out = []
    for s in segs:
        parts = [p.strip() for p in _SENT_END.split(s["text"]) if p.strip()]
        if len(parts) <= 1 or (s["end"] - s["start"]) < 1.2:
            out.append(s); continue
        # tiny trailing pieces ("ok.") stay with the sentence before them
        merged: list[str] = []
        for p in parts:
            if merged and len(p.split()) < 2:
                merged[-1] += " " + p
            else:
                merged.append(p)
        total = sum(len(p) for p in merged) or 1
        t = s["start"]
        for p in merged:
            d = (s["end"] - s["start"]) * len(p) / total
            out.append({**s, "start": round(t, 2), "end": round(t + d, 2), "text": p}); t += d
    return out


def mmss(t: float) -> str:
    return f"{int(t // 60):02d}:{int(t % 60):02d}"


LEVELS = ("low", "medium", "high")
# Rough memory each speech model needs while it runs (MB, int8). The big ones can use the server's whole free memory, and the operating system then kills the app
# (this really happened on the 16 GB server, which shares its memory with other apps), so a model is only used when it fits.
MODEL_MB = {"gu-medium": 1500, "mr-small": 900, "large-v3": 4200, "large-v3-turbo": 2300, "medium": 2000, "hi": 1700, "small": 900, "gu": 900, "hi-fast": 900, "base": 500, "mr": 4200}
TRANSLATOR_MB = 2200


def available_mb() -> float:
    """Memory this app can still use, in MB: the smaller of the machine's free memory and what is left under the container's limit. Large when it cannot be read (Windows, macOS)."""
    best = float("inf")
    try:
        for ln in open("/proc/meminfo"):
            if ln.startswith("MemAvailable:"):
                best = min(best, int(ln.split()[1]) / 1024)
    except OSError:
        pass
    try:
        lim = open("/sys/fs/cgroup/memory.max").read().strip()
        if lim != "max":
            cur = int(open("/sys/fs/cgroup/memory.current").read())
            best = min(best, (int(lim) - cur) / 1048576)
    except (OSError, ValueError):
        pass
    return best if best != float("inf") else 1e9


def model_that_fits(language: str | None, accuracy: str | None, free_mb: float | None = None) -> tuple[str, str, str | None]:
    """(model, level used, reason it was lowered or None): the best model at the chosen level that fits in memory, else the next lighter level."""
    free = available_mb() if free_mb is None else free_mb
    wanted = level_of(accuracy)
    lv = wanted
    while True:
        m = pick_model(language, lv)
        if MODEL_MB.get(m, 1000) * 1.1 <= free or lv == "low":
            reason = None if lv == wanted else f"The {wanted} level needs about {MODEL_MB.get(pick_model(language, wanted), 0) / 1000:.1f} GB of free memory and this server has {free / 1000:.1f} GB, so the {lv} level was used."
            return m, lv, reason
        lv = {"high": "medium", "medium": "low"}[lv]

# Which speech model each accuracy level uses. Speed depends directly on this choice: a bigger model hears more correctly but takes longer.
#   low     fastest: small models (about half the length of the audio on a 4-core server)
#   medium  balanced: the faster large model, or the Hindi medium model
#   high    most accurate: the largest model (about 3 times the length of the audio or more) - the default
MODELS = {
    "low": {"gu": "gu", "hi": "hi-fast", "mr": "large-v3-turbo", "en": "base"},
    "medium": {"gu": "gu", "hi": "hi", "mr": "large-v3-turbo", "en": "small"},        # Gujarati: the small tuned model with a wider search (turbo was less accurate on Gujarati in our tests)
    "high": {"gu": "gu", "hi": "hi", "mr": "large-v3", "en": "large-v3"},        # Gujarati: the tuned model is both faster and more accurate than large-v3 (it wrote "ઓર્ડર સમયસર", large-v3 "ઓડર સમેસર"); High gives it the widest search
}


def level_of(accuracy: str | None) -> str:
    """Accepts low/medium/high (and the old fast/accurate)."""
    a = (accuracy or "high").lower()
    return {"fast": "low", "accurate": "high"}.get(a, a if a in LEVELS else "high")


def pick_model(language: str | None, accuracy: str | None) -> str:
    """Speech model for a language at an accuracy level. Gujarati, Hindi and Marathi never use plain small Whisper above the low level: it is far less accurate on them."""
    lv = level_of(accuracy)
    lang = language if language in ("gu", "hi", "mr", "en") else "en"
    from . import stt_models
    if lang == "mr" and stt_models.has_local("mr-small"):
        return "mr-small"                 # the tuned Marathi model beats the big general one (character errors 17 percent against 29), at every level
    if lang == "gu" and stt_models.has_local("gu-medium") and lv != "low":
        return "gu-medium" if lv == "high" else "gu"       # High: the tuned medium model (the most accurate, about 4x slower); Medium: the tuned small one with a wide search (large-v3 was slower and less accurate than both)
    if lang == "mr" and os.getenv("DOCBRAIN_MR_MODEL") and lv != "low":
        return "mr"                       # a Marathi model tuned for the language, when one is configured
    return MODELS[lv][lang]


def fallback_model(language: str | None, accuracy: str | None) -> str | None:
    """The next faster model, used only as a last resort when the chosen one cannot run (not enough memory, a failed download)."""
    lv = level_of(accuracy)
    nxt = {"high": "medium", "medium": "low", "low": None}[lv]
    return pick_model(language, nxt) if nxt else None


def ai_language_judge(texts: dict, probs: dict) -> tuple[str, float] | None:
    """A second reader for the language: several speech models each tried to write the start of the recording (Gujarati, Hindi, English letters); the AI model, which knows the languages,
    says which attempt reads as natural sentences of a real language and so which language was spoken (the rules cannot tell short Gujarati, Hindi and Marathi apart reliably).
    None when no AI is available or its answer is unusable; the rule based choice then stands."""
    if not settings.api_key():
        return None
    def tidy(t: str) -> str:
        return re.sub(r"(.)\1{2,}", r"\1", (t or "").strip())[:240]       # (a model stuck in a loop writes the same letter again and again: that confuses the reader)
    cands = {k: tidy(texts.get(k)) for k in ("gu", "hi", "mr", "en")}
    if probs.get("en", 0.0) < 0.3:
        cands["en"] = ""                       # forcing English onto other speech gives fluent invented English: it is only offered when Whisper itself hears real English
    if sum(1 for v in cands.values() if v) < 2:
        return None
    if max(len(v.split()) for v in cands.values()) < 4:
        return None                            # a fragment of one to three words is too little to judge a language from
    lines = [f"Attempt A (a Gujarati speech model, Gujarati letters): {cands['gu'] or '(nothing)'}",
             f"Attempt B (a Hindi speech model, Devanagari letters): {cands['hi'] or '(nothing)'}",
             f"Attempt C (an English speech model): {cands['en'] or '(nothing)'}"]
    if cands["mr"]:
        lines.append(f"Attempt D (a Marathi speech model, Devanagari letters): {cands['mr']}")
    sys_p = ("Several speech models each wrote the SAME audio in their own language, so only one attempt is in the language really spoken and the others are nonsense that merely looks fluent. "
             "Which language was spoken: gu (Gujarati), hi (Hindi), mr (Marathi) or en (English)? The right attempt forms natural words and grammar. "
             "Marathi shows in Devanagari with words like आहे, आणि, मी, तुम्ही, केले, काय; Hindi with है, हैं, मुझे, आप, क्या; Gujarati with છે, તમે, મને, શું, કઈ. "
             "Reply with just the two letters: gu, hi, mr or en.")
    raw = ""
    for _try in range(2):                                           # free models are sometimes busy (and answer nothing to long or JSON style prompts): one more try
        raw = ai.complete(sys_p, "\n".join(lines), max_tokens=200, timeout=40, models=3)
        if raw:
            break
    low = (raw or "").lower()
    m = re.search(r"\b(gu|hi|mr|en)\b", low) or re.search(r"\b(gujarati|hindi|marathi|english)\b", low)
    if not m:
        return None
    lang = {"gujarati": "gu", "hindi": "hi", "marathi": "mr", "english": "en"}.get(m.group(1), m.group(1))
    try:
        conf = float((_json_from(raw) or {}).get("confidence", 0.8))   # (the plain answer has no number: it counts as 0.8)
    except (TypeError, ValueError, AttributeError):
        conf = 0.8
    return (lang, conf) if lang in ("gu", "hi", "mr", "en") else None


def build_report(path: str, name: str, **kw) -> dict:
    tmp: list[str] = []
    try:
        return _build_report(path, name, tmp, **kw)
    finally:
        for t in tmp:
            try:
                os.remove(t)
            except OSError:
                pass


def _build_report(path: str, name: str, tmp: list, *, language: str | None = None, accuracy: str = "high", translate: bool = True,
                  progress: Callable[..., None] | None = None) -> dict:
    prog = progress or (lambda *a, **k: None)
    lang_arg = None if language in (None, "", "auto") else language

    prog(0.01, "Reading the audio")
    samples = decode(path)
    total = len(samples) / SR
    if total < 0.3:
        raise RuntimeError("That recording is too short.")
    clean, audio_q = condition(samples)
    if audio_q["silent"]:
        raise RuntimeError("The recording is silent: the microphone captured no sound. Check that the right microphone is selected and not muted, then record again.")
    import tempfile
    fd, wav = tempfile.mkstemp(suffix=".wav", prefix="docbrain-asr-"); os.close(fd); tmp.append(wav)
    write_wav(clean, wav)
    path = wav                                          # the speech model hears the conditioned copy; the tone is measured on `samples`
    prog(0.04, "Preparing the speech models", duration=round(total, 1))

    def on_event(m: dict, lo: float, hi: float, what: str):
        st = m.get("stage")
        if st == "download":
            prog(lo + (hi - lo) * 0.5 * m["progress"], f"Downloading the {m.get('model', 'speech')} model, one time only ({m['mb']} of {m['total_mb']} MB)", download=True)
        elif st == "load":
            prog(lo + (hi - lo) * 0.5, f"Loading the {m.get('model', 'speech')} model")
        elif st == "retry":
            prog(lo + (hi - lo) * 0.6, "Checking a doubtful stretch again")
        elif st == "transcribe":
            if m.get("segment") and m["segment"]["text"].strip():
                partial.append(m["segment"])
            prog(lo + (hi - lo) * (0.2 + 0.8 * m["progress"]), what, partial=list(partial[-40:]))

    partial: list[dict] = []
    # 1) which language? (not needed when the person chose one)
    detected = None
    if lang_arg is None:
        prog(0.06, "Detecting the language")
        detected = live_stt.detect(path, on_event=lambda m: on_event(m, 0.05, 0.2, "Detecting the language"), careful=audio_q["poor"], thorough=True)
        lang_guess = detected["language"]
        judged = ai_language_judge(detected.get("texts") or {}, detected.get("probs") or {})
        detected["judge_said"] = judged[0] if judged else None; detected["judge_confidence"] = judged[1] if judged else None
        ok_choice = bool(judged) and ((judged[0] == "en" and (detected.get("probs") or {}).get("en", 0) >= 0.3) or (judged[0] != "en" and len(((detected.get("texts") or {}).get(judged[0]) or "").split()) >= 3))
        if judged and ok_choice and judged[0] != lang_guess and judged[1] >= 0.7:
            detected["rule_language"] = lang_guess; detected["judge"] = judged[0]
            lang_guess = detected["language"] = judged[0]               # the AI reader overrules the rules only when it is sure
    else:
        lang_guess = lang_arg
    model, used_level, lowered = model_that_fits(lang_guess, accuracy)
    accuracy = used_level

    # 2) speech to text with the model made for that language
    prog(0.2, "Transcribing", duration=round(total, 1))
    beam = 5 if model in ("hi", "hi-fast", "gu", "gu-medium", "mr-small", "small", "medium") and level_of(accuracy) != "low" else 1     # a wider search from Medium up
    try:
        res = live_stt.analyze(path, language=lang_guess, model=model, on_event=lambda m: on_event(m, 0.2, 0.62, "Transcribing"), vad=True, beam=beam)
    except Exception:
        fb = fallback_model(lang_guess, accuracy)        # last resort: a lighter model rather than no result
        if not fb or fb == model:
            raise
        prog(0.2, "That model could not run here, using a lighter one", duration=round(total, 1))
        model = fb
        res = live_stt.analyze(path, language=lang_guess, model=model, on_event=lambda m: on_event(m, 0.2, 0.62, "Transcribing"), vad=True, beam=1)
    lang = lang_guess
    segs = [s for s in res.get("segments", []) if s["text"].strip()] or ([{"start": 0.0, "end": round(total, 2), "text": res.get("text", "").strip(), "logprob": -0.5}] if res.get("text", "").strip() else [])
    if not segs:
        raise RuntimeError("No clear speech could be made out in that recording." + (" The voice is very quiet or the room very noisy: record again closer to the microphone in a quieter place, or upload a clearer file." if audio_q["poor"] else ""))
    for s in segs:
        s["text"] = fix_script(s["text"], lang)
    segs = split_sentences(segs)
    for s in segs:
        s["unsure"] = float(s.get("logprob", 0)) < -1.0     # Whisper itself was not confident about this stretch
    words = lambda t: max(1, len(t.split()))
    n_words = [words(s["text"]) for s in segs]

    non_en = lang != "en"
    prog(0.66, "Translating to English" if (non_en and translate) else "Measuring the voice")
    from concurrent.futures import ThreadPoolExecutor

    def measure():
        out = []
        for s, nw in zip(segs, n_words):
            a, b = int(s["start"] * SR), max(int(s["end"] * SR), int(s["start"] * SR) + 1)
            out.append(segment_features(samples[a:b], nw))
        return out

    with ThreadPoolExecutor(max_workers=1) as ex:        # audio measurements (CPU) alongside the translation
        f_feats = ex.submit(measure)
        engine = None
        if non_en and translate:
            tr = live_stt.translate([s["text"] for s in segs], lang, on_event=lambda m: on_event(m, 0.62, 0.78, "Translating to English"), small=available_mb() < TRANSLATOR_MB * 1.1)
            for s, e in zip(segs, tr):
                s["en"] = e
            engine = "NLLB-200 (offline)"
        feats = f_feats.result()
    for s in segs:
        s.setdefault("en", s["text"] if not non_en else "")
    prog(0.8, "Reading the sentiment of the words")
    scores, who = sentiments([s["en"] or s["text"] for s in segs], [s["text"] for s in segs] if non_en else None)
    for s, sc in zip(segs, scores):
        s["text_sentiment"] = sc

    prog(0.88, "Working out the emotion of each sentence")
    # The voice is measured in short windows (about 1.5 s) as well as per sentence: one long sentence can start neutral, turn angry and end calm.
    # Each window is compared with the speaker's own other windows, which also gives enough samples for a fair comparison in a short recording.
    wins: list[dict] = []
    for si, s in enumerate(segs):
        s["start"], s["end"] = float(s["start"]), float(s["end"])
        dur = max(0.1, s["end"] - s["start"])
        k = max(1, round(dur / 1.5)); step = dur / k
        for j in range(k):
            t0 = s["start"] + j * step
            a_, b_ = int(t0 * SR), max(int((t0 + step) * SR), int(t0 * SR) + 1)
            wins.append({"start": t0, "end": t0 + step, "seg": si, "f": segment_features(samples[a_:b_], max(1, round(n_words[si] * step / dur)))})
    pool = [w["f"] for w in wins]
    for w in wins:
        w["arousal"], w["tone_valence"] = tone_scores(w["f"], pool)
    for si, s in enumerate(segs):
        ws = [w for w in wins if w["seg"] == si]
        ts = s["text_sentiment"]
        blend = lambda va: float(np.clip(0.55 * ts + 0.45 * va, -1, 1)) if abs(ts) > 0.02 else float(np.clip(0.5 * va, -1, 1))
        for w in ws:
            w["valence"] = blend(w["tone_valence"]); w["label"] = emotion_of(w["arousal"], w["valence"], ts)[0]
        ar = float(np.mean([w["arousal"] for w in ws])); va = float(np.mean([w["tone_valence"] for w in ws]))
        val = blend(va)
        share: dict[str, float] = {}
        for w in ws:
            share[w["label"]] = share.get(w["label"], 0.0) + (w["end"] - w["start"])
        label = max(share, key=share.get)            # the feeling that lasts longest in this sentence
        _, conf = emotion_of(ar, val, ts)
        s.update(features=feats[si], arousal=round(ar, 2), valence_tone=round(va, 2), valence=round(val, 2), emotion=label, confidence=conf, emoji=EMOTIONS[label])
    # smooth the window labels (a single odd window should not flip the story), then list the changes of feeling in order
    labs = [w["label"] for w in wins]
    smooth = [max(set(labs[max(0, i - 1):i + 2]), key=lambda L: (labs[max(0, i - 1):i + 2].count(L), L == labs[i])) for i in range(len(labs))]
    arc: list[dict] = []
    for w, L in zip(wins, smooth):
        w["emotion"] = L
        if arc and arc[-1]["emotion"] == L:
            arc[-1]["end"] = round(w["end"], 2)
        else:
            arc.append({"emotion": L, "emoji": EMOTIONS[L], "start": round(w["start"], 2), "end": round(w["end"], 2)})
    # a feeling that lasts under 3 seconds is noise, not a change: fold it into the one before (or after, at the start)
    changed = True
    while changed and len(arc) > 1:
        changed = False
        for i, a_ in enumerate(arc):
            if a_["end"] - a_["start"] < 3.0 and len(arc) > 1:
                j = i - 1 if i > 0 else 1
                arc[j]["start"], arc[j]["end"] = min(arc[j]["start"], a_["start"]), max(arc[j]["end"], a_["end"])
                arc.pop(i); changed = True
                break
        merged: list[dict] = []
        for a_ in arc:
            if merged and merged[-1]["emotion"] == a_["emotion"]:
                merged[-1]["end"] = a_["end"]
            else:
                merged.append(a_)
        arc = merged
    for w in wins:
        for a_ in arc:
            if a_["start"] - 0.01 <= w["start"] < a_["end"] - 0.01:
                w["emotion"] = a_["emotion"]; break
    timeline = [{"start": round(w["start"], 2), "end": round(w["end"], 2), "arousal": round(w["arousal"], 2), "valence": round(w["valence"], 2), "emotion": w["emotion"]} for w in wins]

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
    for w in wins:
        counts[w["emotion"]] = counts.get(w["emotion"], 0) + (w["end"] - w["start"])
    tot = sum(counts.values()) or 1
    dist = [{"emotion": k, "emoji": EMOTIONS[k], "share": round(v / tot, 3)} for k, v in sorted(counts.items(), key=lambda kv: -kv[1])]
    speech = sum(s["end"] - s["start"] for s in segs)
    f0s = [f["f0_mean"] for f in feats if f["f0_mean"]]
    wpm = round(60 * sum(n_words) / max(speech, 0.1))
    mean_val = float(np.mean([s["valence"] for s in segs]))
    mean_ar = float(np.mean([s["arousal"] for s in segs]))
    overall, oconf = emotion_of(mean_ar, mean_val, float(np.average([x["text_sentiment"] for x in segs], weights=[max(0.3, x["end"] - x["start"]) for x in segs])))
    # sentiment of the WORDS over the whole recording: duration-weighted, with "mixed" when both good and bad parts take a real share of the time
    wts = [max(0.3, x["end"] - x["start"]) for x in segs]
    words_score = round(float(np.average([x["text_sentiment"] for x in segs], weights=wts)), 2)
    pos_share = sum(w for w, x in zip(wts, segs) if x["text_sentiment"] > 0.25) / sum(wts)
    neg_share = sum(w for w, x in zip(wts, segs) if x["text_sentiment"] < -0.25) / sum(wts)
    words_sentiment = "mixed" if (pos_share >= 0.25 and neg_share >= 0.25) else "positive" if words_score > 0.15 else "negative" if words_score < -0.15 else "neutral"
    half = max(1, len(wins) // 2)
    trend = float(np.mean([w["arousal"] for w in wins[half:]]) - np.mean([w["arousal"] for w in wins[:half]])) if len(wins) >= 2 else 0.0
    prog(1.0, "Done")
    rep = {
        "name": name, "language": lang, "language_name": LANG_NAMES.get(lang, lang),
        "language_probability": round(max((detected or {}).get("probs", {}).values(), default=0.0), 2) if detected else None,
        "language_chosen_by": "you" if lang_arg else ("detection and AI" if (detected or {}).get("judge") else "detection"), "language_scores": (detected or {}).get("scores"),
        "language_confident": True if lang_arg else bool((detected or {}).get("confident", True)), "language_runner_up": (detected or {}).get("runner_up"),
        "sentiment_by": who, "unsure_segments": sum(1 for s in segs if s.get("unsure")),
        "duration": round(total, 1), "model": model, "accuracy_level": level_of(accuracy), "accuracy_lowered": lowered, "translation_engine": engine if non_en else None, "audio_quality": audio_q, "language_attempts": (detected or {}).get("texts") if detected else None, "language_judge": {"rules": (detected or {}).get("rule_language") or (detected or {}).get("language"), "ai": (detected or {}).get("judge_said"), "confidence": (detected or {}).get("judge_confidence")} if detected else None, "recording_quality_warning": bool(segs and sum(1 for s in segs if s.get("unsure")) / len(segs) > 0.4), "ai_used": who == "ai" or bool(info),
        "overall": {"emotion": overall, "emoji": EMOTIONS[overall], "confidence": oconf, "arousal": round(mean_ar, 2), "valence": round(mean_val, 2),
                    "sentiment": words_sentiment, "sentiment_score": words_score,
                    "energy_trend": "rising" if trend > 0.2 else "falling" if trend < -0.2 else "steady"},
        "stats": {"speech_seconds": round(speech, 1), "pause_seconds": round(max(0.0, total - speech), 1), "words_per_minute": wpm,
                  "pitch_hz": round(float(np.median(f0s))) if f0s else None, "pitch_variation_semitones": round(float(np.mean([f["f0_std_st"] for f in feats if f["f0_std_st"]] or [0])), 1),
                  "loudness_db": round(float(np.mean([f["rms_db"] for f in feats])), 1), "segments": len(segs)},
        "distribution": dist, "mismatches": flags, "arc": arc, "timeline": timeline,
        "summary": summary.get("summary", ""), "key_points": summary.get("key_points", []), "action_items": summary.get("action_items", []), "topics": summary.get("topics", []),
        "segments": [{"start": s["start"], "end": s["end"], "text": s["text"], "en": s["en"], "emotion": s["emotion"], "emoji": s["emoji"], "confidence": s["confidence"],
                      "arousal": s["arousal"], "valence": s["valence"], "valence_tone": s["valence_tone"], "text_sentiment": round(s["text_sentiment"], 2),
                      "unsure": bool(s.get("unsure"))} for s in segs],
        "note": "Tone is estimated from pitch, loudness, pace and pauses compared with this speaker's own average, then combined with the sentiment of the words. It is a guide, not a clinical measure.",
    }
    rep["markdown"] = report_markdown(rep)
    return rep


def report_markdown(r: dict) -> str:
    """The report as text, used for the searchable library copy and for exports."""
    L = [f"# Voice report: {r['name']}", "", f"- Language: {r['language_name']}" + (f" (detected, {int((r.get('language_probability') or 0) * 100)}% sure)" if r.get("language_probability") else ""),
         f"- Length: {r['duration']} s, speech {r['stats']['speech_seconds']} s, pauses {r['stats']['pause_seconds']} s, about {r['stats']['words_per_minute']} words per minute",
         f"- Overall tone: {r['overall']['emotion']} ({r['overall']['energy_trend']} energy), sentiment of the words: {r['overall']['sentiment']}"]
    if len(r.get("arc") or []) > 1:
        L.append("- How the feeling changed: " + " -> ".join(f"{a['emotion']} ({mmss(a['start'])})" for a in r["arc"]))
    L.append("")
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


def start_job(path: str, name: str, *, language=None, accuracy="high", translate=True, on_done: Callable[[dict], dict] | None = None, cleanup: str | None = None) -> str:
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
