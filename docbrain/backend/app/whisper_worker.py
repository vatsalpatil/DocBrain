"""Speech-to-text child process (faster-whisper).

Why a separate process: ctranslate2/PyAV crash the whole interpreter on Windows when loaded after lxml/Pillow/pypdf, so isolating it keeps the API alive.

  python -m app.whisper_worker FILE        one file, prints {"text": ...} as the last line (used for uploads)
  python -m app.whisper_worker --serve     long-lived: reads one JSON request per line, loads each model once, writes JSON lines back:
        request   {"path": "...", "model": "base|small|...", "language": "hi|gu|en|null", "task": "transcribe|translate", "vad": true}
                  {"preload": "small"}                                   (load, and if needed download, a model ahead of time)
        events    {"stage": "download", "progress": 0.4, "mb": 600, "total_mb": 1500}      model download progress
                  {"stage": "load"}                                                          loading the model into memory
                  {"stage": "transcribe", "progress": 0.42, "segment": {"start", "end", "text"}}   one per recognised segment
        answer    {"text", "segments": [...], "language", "language_probability", "duration"}  or  {"preloaded": "small"}  or  {"error": "..."}
A plain path on a line (no JSON) is still accepted.
"""
import json
import os
import sys

DEFAULT_MODEL = os.getenv("WHISPER_MODEL", "base")            # quick English dictation
MULTI_MODEL = os.getenv("WHISPER_MODEL_MULTI", "small")        # Hindi, Gujarati and other languages need a bigger model to be accurate
THREADS = min(8, os.cpu_count() or 4)
_FILES = ["config.json", "preprocessor_config.json", "model.bin", "tokenizer.json", "vocabulary.*"]


def local_model(name: str, emit) -> str:
    """Folder of a model, downloading it first (with progress events) if it is not on this computer yet. Falls back to the model name."""
    try:
        from faster_whisper.utils import _MODELS
        from huggingface_hub import snapshot_download
        from huggingface_hub.utils import tqdm as hf_tqdm
        repo = _MODELS.get(name)
        if not repo:
            return name
        try:
            return snapshot_download(repo, allow_patterns=_FILES, local_files_only=True)          # already downloaded
        except Exception:
            pass
        last = [-1.0]

        class Bar(hf_tqdm):
            def update(self, n=1):
                r = super().update(n)
                if self.total and self.total > 5_000_000 and self.n / self.total - last[0] >= 0.01:   # the big model file
                    last[0] = self.n / self.total
                    emit({"stage": "download", "progress": round(self.n / self.total, 3), "mb": round(self.n / 1e6), "total_mb": round(self.total / 1e6), "model": name})
                return r
        return snapshot_download(repo, allow_patterns=_FILES, tqdm_class=Bar)
    except Exception:
        return name


def _bad(text: str, lang: str | None) -> bool:
    """Did a greedy pass go wrong? Whisper sometimes loops on one syllable or slips into the wrong script, and only a retry at a higher temperature fixes that."""
    import zlib
    t = text.strip()
    if len(t) < 20:
        return False
    if len(t) / max(1, len(zlib.compress(t.encode("utf-8")))) > 3.2:       # the same few characters over and over
        return True
    expect = {"hi": (0x0900, 0x097F), "mr": (0x0900, 0x097F), "ne": (0x0900, 0x097F), "gu": (0x0A80, 0x0AFF), "en": (0x0041, 0x024F)}.get(lang or "")
    letters = [c for c in t if c.isalpha()]
    if expect and letters:
        ok = sum(expect[0] <= ord(c) <= expect[1] for c in letters) + (sum(0x0900 <= ord(c) <= 0x097F for c in letters) if lang == "gu" else 0)   # Gujarati is written in Devanagari letters by Whisper
        return ok / len(letters) < 0.6
    return False


def _decode(model, req: dict, emit, retry: bool) -> dict:
    lang = req.get("language")
    lang = None if lang in (None, "", "auto") else lang
    kw = {"vad_filter": True, "vad_parameters": {"min_silence_duration_ms": 400}} if req.get("vad") else {}   # skip long silences: faster
    # One greedy pass is several times faster: Whisper's default retries a doubtful stretch up to six times at higher temperatures. The retry is kept as a safety net.
    temp = [0.0, 0.2, 0.4, 0.6] if retry else 0.0
    segs, info = model.transcribe(req["path"], language=lang, task=req.get("task", "transcribe"), beam_size=int(req.get("beam", 1)),
                                  condition_on_previous_text=False, temperature=temp, **kw)
    out, total = [], max(float(info.duration or 0), 0.01)
    for s in segs:
        seg = {"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()}
        out.append(seg)
        if not retry:
            emit({"stage": "transcribe", "progress": round(min(1.0, s.end / total), 3), "segment": seg, "language": info.language})
    return {"text": " ".join(x["text"] for x in out if x["text"]), "segments": out, "language": info.language,
            "language_probability": round(float(info.language_probability or 0), 3), "duration": round(float(info.duration or 0), 2)}


def _run(model, req: dict, emit) -> dict:
    r = _decode(model, req, emit, retry=False)
    if _bad(r["text"], req.get("language") if req.get("language") not in (None, "", "auto") else r["language"]):
        emit({"stage": "retry", "progress": 0.0})
        r = _decode(model, req, lambda _m: None, retry=True)
    return r


def main(path: str) -> None:
    from faster_whisper import WhisperModel
    model = WhisperModel(DEFAULT_MODEL, device="cpu", compute_type="int8", cpu_threads=THREADS)
    r = _run(model, {"path": path}, lambda _m: None)
    sys.stdout.write("\n" + json.dumps({"text": r["text"]}) + "\n")


def serve() -> None:
    from faster_whisper import WhisperModel
    models: dict = {}

    def emit(o: dict):
        sys.stdout.write(json.dumps(o, ensure_ascii=True) + "\n"); sys.stdout.flush()

    def get(name: str):
        if name not in models:
            path = local_model(name, emit)
            emit({"stage": "load", "model": name})
            models[name] = WhisperModel(path, device="cpu", compute_type="int8", cpu_threads=THREADS)
        return models[name]

    get(DEFAULT_MODEL)
    emit({"ready": True})
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line) if line.startswith("{") else {"path": line}
            if req.get("preload"):
                get(req["preload"]); emit({"preloaded": req["preload"]}); continue
            emit(_run(get(req.get("model") or DEFAULT_MODEL), req, emit))
        except Exception as e:  # keep serving after a bad recording
            emit({"error": str(e)[:300]})


if __name__ == "__main__":
    serve() if sys.argv[1] == "--serve" else main(sys.argv[1])
