"""Speech and translation child process (faster-whisper + CTranslate2).

Why a separate process: ctranslate2/PyAV crash the whole interpreter on Windows when loaded after lxml/Pillow/pypdf, so isolating it keeps the API alive.

  python -m app.whisper_worker FILE        one file, prints {"text": ...} as the last line (used for uploads)
  python -m app.whisper_worker --serve     long-lived: reads one JSON request per line, keeps models loaded, writes JSON lines back.
    requests
      {"path", "model": "base|small|medium|large-v3|gu|hi|mr", "language": "hi|gu|en|null", "task": "transcribe|translate", "vad": true, "beam": 1}
      {"detect": path}                                     which of English, Hindi, Gujarati, Marathi is spoken (see detect())
      {"translate": [texts], "lang": "gu"}                 offline translation to English with NLLB
      {"preload": "gu"}                                    load (and, the first time, download) a model ahead of time
    events    {"stage": "download"|"load"|"transcribe"|"retry", ...}
    answers   transcript {"text","segments":[{"start","end","text","logprob"}],"language","language_probability","duration"} | {"language","probs","scores"} | {"translations":[...]} | {"preloaded"} | {"error"}
A plain path on a line (no JSON) is still accepted.
"""
import json
import math
import os
import sys

from app import stt_models

DEFAULT_MODEL = os.getenv("WHISPER_MODEL", "base")            # quick English dictation
def _spare_threads() -> int:
    """How many CPU threads to use right now: the cores the other apps are not using. A busy machine gets 1 or 2, an idle one gets up to 8."""
    n = os.cpu_count() or 4
    try:
        busy = os.getloadavg()[0]
    except (AttributeError, OSError):
        busy = n / 2
    return int(max(1, min(8, round(n - busy))))


def _be_nice() -> None:
    """Run at low priority, so the other apps on the machine always come first."""
    try:
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)   # BELOW_NORMAL
        else:
            os.nice(15)
    except Exception:
        pass


IDLE_SECONDS = int(os.getenv("DOCBRAIN_MODEL_IDLE", "45"))      # models are dropped from memory this long after the last request
SUPPORTED = ["en", "hi", "gu", "mr"]


def collapse_loops(text: str) -> str:
    """Whisper sometimes gets stuck repeating a few words at the end ("जो बार जो बार जो बार..."). Keep the real words, drop the repetition."""
    import re
    w = text.split()
    for n in range(1, 8):
        i = 0
        while i + 3 * n <= len(w):
            if w[i:i + n] == w[i + n:i + 2 * n] == w[i + 2 * n:i + 3 * n]:
                j = i + n
                while w[j:j + n] == w[i:i + n]:
                    j += n
                w = w[:i + n] + w[j:]          # keep one copy
            else:
                i += 1
    return re.sub(r"\s+", " ", " ".join(w)).strip()


def _bad(text: str, lang: str | None) -> bool:
    """Did a greedy pass go wrong? Whisper sometimes loops on one syllable or slips into the wrong script; only a retry at a higher temperature fixes that."""
    import zlib
    t = text.strip()
    if len(t) < 20:
        return False
    if len(t) / max(1, len(zlib.compress(t.encode("utf-8")))) > 3.2:       # the same few characters over and over
        return True
    expect = {"hi": (0x0900, 0x097F), "mr": (0x0900, 0x097F), "ne": (0x0900, 0x097F), "gu": (0x0A80, 0x0AFF), "en": (0x0041, 0x024F)}.get(lang or "")
    letters = [c for c in t if c.isalpha()]
    if expect and letters:
        ok = sum(expect[0] <= ord(c) <= expect[1] for c in letters) + (sum(0x0900 <= ord(c) <= 0x097F for c in letters) if lang == "gu" else 0)
        return ok / len(letters) < 0.6
    return False


INDIC = ("gu", "hi", "mr")
MAX_PIECE_S = 7.0
PAUSE_S = 0.28          # a silence this long ends a phrase
MIN_PIECE_S = 1.4       # (never leave a stray piece shorter than this)


def _split(x, max_s: float = MAX_PIECE_S) -> list:
    """[(offset in seconds, samples)]: the recording cut into phrases at its pauses.
    Why: (1) the tuned Gujarati/Hindi/Marathi models stop writing after the FIRST sentence of a stretch that holds two ("તમે કઈ ભાષામાં બોલી શકો છો? મને એ ભાષા બોલો…" came out
    as the first half only), so every pause of PAUSE_S ends a piece; (2) their letters take several byte tokens each, so a long stretch also runs into the model's length limit
    and ends in a broken letter, so no piece is longer than `max_s` (cut at its quietest moment)."""
    import numpy as np
    sr = 16000
    hop = sr // 50                                   # 20 ms frames
    n = len(x) // hop
    if n < 10:
        return [(0.0, x)]
    e = (x[: n * hop].reshape(n, hop) ** 2).mean(axis=1)
    db = 10 * np.log10(np.convolve(e, np.ones(3) / 3, mode="same") + 1e-12)
    floor, loud = float(np.percentile(db, 10)), float(np.percentile(db, 90))
    quiet = db < floor + 0.35 * (loud - floor) if loud - floor >= 12 else np.zeros(n, dtype=bool)      # near the room's own noise level: a pause (nothing to find when speech barely rises above the noise)
    cuts, i = [], 0
    while i < n:                                      # the middle of every silence of at least PAUSE_S
        if quiet[i]:
            j = i
            while j < n and quiet[j]:
                j += 1
            if (j - i) * hop >= PAUSE_S * sr and i > 0 and j < n:
                cuts.append((i + j) // 2 * hop)
            i = j
        else:
            i += 1
    bounds = [0] + cuts + [len(x)]
    pieces = []
    for a_, b_ in zip(bounds, bounds[1:]):
        if pieces and (b_ - a_) < MIN_PIECE_S * sr:   # a very short stretch joins the one before it
            pieces[-1] = (pieces[-1][0], b_)
        else:
            pieces.append((a_, b_))
    if len(pieces) > 1 and (pieces[0][1] - pieces[0][0]) < MIN_PIECE_S * sr:
        pieces[1] = (pieces[0][0], pieces[1][1]); pieces.pop(0)
    out = []
    for a_, b_ in pieces:                             # still too long: cut at the quietest moment
        start = a_
        while b_ - start > max_s * sr * 1.1:
            lo, hi = start // hop + int(max_s * 0.55 * 50), start // hop + int(max_s * 50)
            cut = (lo + int(np.argmin(db[lo:hi]))) * hop
            out.append((start / sr, x[start:cut])); start = cut
        out.append((start / sr, x[start:b_]))
    return out


def _decode(model, audio, req: dict, emit, retry: bool, lang: str | None) -> dict:
    kw = {"vad_filter": True, "vad_parameters": {"min_silence_duration_ms": 400}} if req.get("vad") else {}   # skip long silences: faster
    if req.get("prompt"):
        kw["initial_prompt"] = req["prompt"]           # a few typical words of the language and topic steer spelling (Whisper then writes "ક્ષેત્ર", not a similar-sounding wrong word)
    temp = [0.0, 0.2, 0.4, 0.6] if retry else 0.0      # one greedy pass is several times faster than Whisper's default retries; the retry is a safety net
    pieces = [(0.0, audio)]
    if lang in INDIC:
        from faster_whisper.audio import decode_audio
        arr = decode_audio(audio, sampling_rate=16000) if isinstance(audio, str) else audio
        pieces = _split(arr)
    out, dur, detected = [], 0.0, None
    total = max(sum(len(a) / 16000 for _o, a in pieces) if lang in INDIC else 0.0, 0.01)
    for off, part in pieces:
        segs, info = model.transcribe(part, language=lang, task=req.get("task", "transcribe"), beam_size=int(req.get("beam", 1)), condition_on_previous_text=False,
                                      temperature=temp, **kw)
        detected = detected or info
        if lang not in INDIC:
            total = max(float(info.duration or 0), 0.01)
        for s in segs:
            t = collapse_loops(s.text.strip()).replace("\ufffd", "").strip()       # a letter cut in half at the end of a stretch shows as a broken character: drop it
            seg = {"start": round(s.start + off, 2), "end": round(s.end + off, 2), "text": t, "logprob": round(float(s.avg_logprob), 3)}
            out.append(seg)
            if not retry:
                emit({"stage": "transcribe", "progress": round(min(1.0, seg["end"] / total), 3), "segment": seg, "language": lang or info.language})
        dur += float(info.duration or 0)
    info = detected
    return {"text": " ".join(x["text"] for x in out if x["text"]), "segments": out, "language": lang or info.language,
            "language_probability": round(float(info.language_probability or 0), 3) if not lang else 1.0, "duration": round(dur, 2)}


def _conf(res: dict) -> float:
    """Average log-probability of what a model heard, weighted by segment length (closer to 0 is more confident)."""
    segs = [s for s in res["segments"] if s["text"]]
    if not segs:
        return -9.0
    w = [max(0.1, s["end"] - s["start"]) for s in segs]
    return sum(s["logprob"] * x for s, x in zip(segs, w)) / sum(w)


class Engine:
    def __init__(self, emit):
        self.emit = emit
        self.models: dict = {}
        self.order: list[str] = []
        self.nllb = None
        self.nllb_small = False

    def get(self, name: str):
        from faster_whisper import WhisperModel
        if name not in self.models:
            if self.nllb is not None:                    # the translator is big; give its memory back before loading speech models
                self.nllb = None
                import gc; gc.collect()
            path = stt_models.stt_path(name, self.emit)
            if name in ("large-v3", "large-v3-turbo", "medium"):      # big models: free everything else first so the process does not run out of memory
                self.models.clear(); self.order.clear(); self.nllb = None
                import gc; gc.collect()
            self.emit({"stage": "load", "model": name})
            self.models[name] = WhisperModel(path, device="cpu", compute_type="int8", cpu_threads=_spare_threads())
            self.order.append(name)
            while len(self.order) > 5:                    # keep memory in check (the small models are only a few hundred MB each; a bigger cache stops them being reloaded on every request): drop the least recently used model (never the one just loaded)
                old = self.order.pop(0)
                self.models.pop(old, None)
        else:
            self.order.remove(name); self.order.append(name)
        return self.models[name]

    def transcribe(self, req: dict) -> dict:
        lang = req.get("language")
        lang = None if lang in (None, "", "auto") else lang
        name = req.get("model") or DEFAULT_MODEL
        if name in stt_models.SPECIALIST or name == "hi-fast":
            lang = name[:2]
        model = self.get(name)
        audio = req["path"]
        r = _decode(model, audio, req, self.emit, False, lang)
        if _bad(r["text"], lang or r["language"]):
            self.emit({"stage": "retry", "progress": 0.0})
            r = _decode(model, audio, req, lambda _m: None, True, lang)
        return r

    def detect(self, path: str, hint: str | None = None, sticky: bool = False, careful: bool = False, thorough: bool = False) -> dict:
        """Which language is spoken, among English, Hindi, Gujarati and Marathi (what this app supports).
        Whisper's own detection mixes up Gujarati, Hindi and Marathi (they sound alike and share words), and Gujarati mixed with English is worse still.
        So: take Whisper's probabilities restricted to those four; when they are not decisive, let each plausible specialist model transcribe the start
        of the recording and trust the one that hears it with the most confidence."""
        from faster_whisper.audio import decode_audio
        audio = decode_audio(path, sampling_rate=16000)
        det = self.get("base")                 # only the English share is needed from Whisper: the small "base" model gives it in under a second
        _l, _p, allp = det.detect_language(audio, language_detection_segments=1, language_detection_threshold=1.1)
        d = dict(allp)
        probs = {k: float(d.get(k, 0.0)) for k in SUPPORTED}
        z = sum(probs.values()) or 1.0
        probs = {k: v / z for k, v in probs.items()}
        top = max(probs, key=probs.get)
        from app import langid
        clip = audio[: 16000 * (8 if thorough else 15)]            # (the Voice Lab judges the language from the first 8 seconds: four models listen, and more audio only adds waiting)
        text: dict = {}
        whole = len(clip) >= len(audio)
        models = {"gu": ("gu", "gu"), "hi": ("hi-fast", "hi"), "en": ("small", "en"), "mr": ("mr-small", "mr")}
        while True:
            best, need, scores = langid.next_step(probs, text, hint, sticky, careful, thorough)       # the decision itself lives in langid.py, where it is tested on recorded clips
            if best:
                break
            for key in need:
                name, lang = models[key]
                if key == "mr" and not stt_models.has_local("mr-small"):
                    text[key] = ""; continue                      # (the tuned Marathi model is only on servers that have it; no big general model just to look)
                text[key] = _decode(self.get(name), clip, {"beam": 1}, lambda _m: None, False, lang)["text"]
        return {"language": best, "probs": probs, "scores": scores, "confident": best == "en" or scores.get("margin", 1) >= 0.35 or "gu_words" in scores, "runner_up": scores.get("runner_up"),
                "texts": text, "whole": whole}       # `texts` covers the whole recording when `whole`: a short dictation needs no second pass

    def translate(self, texts: list[str], lang: str, small: bool = False) -> list[str]:
        import ctranslate2
        import sentencepiece as spm
        if self.nllb is not None and self.nllb_small != small:
            self.nllb = None
        if self.nllb is None:
            self.nllb_small = small
            self.models.clear(); self.order.clear()          # transcription is done: free the speech models first so the translator fits in memory (they reload in seconds)
            import gc; gc.collect()
            model, sp = stt_models.nllb_paths(self.emit, small)
            self.emit({"stage": "load", "model": "translation"})
            self.nllb = (ctranslate2.Translator(model, device="cpu", compute_type="int8", inter_threads=1, intra_threads=_spare_threads()), spm.SentencePieceProcessor(model_file=sp))
        tr, sp = self.nllb
        src_code = stt_models.NLLB_CODES.get(lang)
        if not src_code or not texts:
            return list(texts)
        from app import langid, loanwords
        known = langid.GU | langid.HI | langid.MR
        prepared = [loanwords.restore(t, known)[0] if lang in ("gu", "hi", "mr") else t for t in texts]     # English words spelled in native letters go back to English first
        idx = [i for i, t in enumerate(texts) if t.strip()]
        batch = [[src_code] + sp.encode(prepared[i], out_type=str) + ["</s>"] for i in idx]
        out = tr.translate_batch(batch, target_prefix=[["eng_Latn"]] * len(batch), beam_size=4, max_decoding_length=256, repetition_penalty=1.1, no_repeat_ngram_size=4)
        res = list(texts)
        for i, o in zip(idx, out):
            res[i] = sp.decode(o.hypotheses[0][1:]).strip()
        return res


def main(path: str) -> None:
    eng = Engine(lambda _m: None)
    r = eng.transcribe({"path": path})
    sys.stdout.write("\n" + json.dumps({"text": r["text"]}) + "\n")


def serve() -> None:
    import threading
    import time
    _be_nice()

    def emit(o: dict):
        sys.stdout.write(json.dumps(o, ensure_ascii=True) + "\n"); sys.stdout.flush()

    eng = Engine(emit)
    busy = threading.Lock()
    last = [time.time()]

    def janitor():
        """Other apps come first: when nothing has been asked for a while, give all the models' memory back."""
        while True:
            time.sleep(10)
            if time.time() - last[0] > IDLE_SECONDS and (eng.models or eng.nllb) and busy.acquire(blocking=False):
                try:
                    eng.models.clear(); eng.order.clear(); eng.nllb = None
                    import gc; gc.collect()
                finally:
                    busy.release()
    threading.Thread(target=janitor, daemon=True).start()
    emit({"ready": True})
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        with busy:
            try:
                req = json.loads(line) if line.startswith("{") else {"path": line}
                if req.get("preload"):
                    if req["preload"] == "translation":
                        eng.translate(["x"], "hi")
                    else:
                        eng.get(req["preload"])
                    emit({"preloaded": req["preload"]})
                elif req.get("detect"):
                    emit(eng.detect(req["detect"], req.get("hint"), bool(req.get("sticky")), bool(req.get("careful")), bool(req.get("thorough"))))
                elif "translate" in req:
                    emit({"translations": eng.translate(req["translate"], req.get("lang", "hi"), bool(req.get("small")))})
                else:
                    emit(eng.transcribe(req))
            except Exception as e:  # keep serving after a bad recording
                emit({"error": str(e)[:300]})
            finally:
                last[0] = time.time()


if __name__ == "__main__":
    serve() if sys.argv[1] == "--serve" else main(sys.argv[1])
