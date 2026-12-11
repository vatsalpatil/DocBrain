"""Speech-to-text child process (faster-whisper).

Why a separate process: ctranslate2/PyAV crash the whole interpreter on Windows when loaded after lxml/Pillow/pypdf, so isolating it keeps the API alive.

  python -m app.whisper_worker FILE        one file, prints {"text": ...} as the last line (used for uploads)
  python -m app.whisper_worker --serve     long-lived: reads one JSON request per line, loads each model once, writes JSON lines back:
        request   {"path": "...", "model": "base|small|...", "language": "hi|gu|en|null", "task": "transcribe|translate"}
        progress  {"progress": 0.42}                      (zero or more)
        answer    {"text", "segments": [{"start","end","text"}], "language", "language_probability", "duration"}   or   {"error": "..."}
A plain path on a line (no JSON) is still accepted.
"""
import json
import os
import sys

DEFAULT_MODEL = os.getenv("WHISPER_MODEL", "base")            # quick English dictation
MULTI_MODEL = os.getenv("WHISPER_MODEL_MULTI", "small")        # Hindi, Gujarati and other languages need a bigger model to be accurate


def _run(model, req: dict, emit) -> dict:
    lang = req.get("language")
    lang = None if lang in (None, "", "auto") else lang
    segs, info = model.transcribe(req["path"], language=lang, task=req.get("task", "transcribe"), beam_size=int(req.get("beam", 1)),
                                  condition_on_previous_text=False, vad_filter=bool(req.get("vad", False)))
    out, total = [], max(float(info.duration or 0), 0.01)
    for s in segs:
        out.append({"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()})
        emit({"progress": round(min(1.0, s.end / total), 3)})
    return {"text": " ".join(x["text"] for x in out if x["text"]), "segments": out, "language": info.language,
            "language_probability": round(float(info.language_probability or 0), 3), "duration": round(float(info.duration or 0), 2)}


def main(path: str) -> None:
    from faster_whisper import WhisperModel
    model = WhisperModel(DEFAULT_MODEL, device="cpu", compute_type="int8")
    r = _run(model, {"path": path}, lambda _m: None)
    sys.stdout.write("\n" + json.dumps({"text": r["text"]}) + "\n")


def serve() -> None:
    from faster_whisper import WhisperModel
    models: dict = {}

    def get(name: str):
        if name not in models:
            models[name] = WhisperModel(name, device="cpu", compute_type="int8")
        return models[name]

    def emit(o: dict):
        sys.stdout.write(json.dumps(o, ensure_ascii=True) + "\n"); sys.stdout.flush()

    get(DEFAULT_MODEL)
    emit({"ready": True})
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line) if line.startswith("{") else {"path": line}
            model_name = req.get("model") or DEFAULT_MODEL
            emit(_run(get(model_name), req, emit))
        except Exception as e:  # keep serving after a bad recording
            emit({"error": str(e)[:300]})


if __name__ == "__main__":
    serve() if sys.argv[1] == "--serve" else main(sys.argv[1])
