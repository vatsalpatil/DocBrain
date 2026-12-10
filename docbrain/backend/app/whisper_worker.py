"""Transcribes one audio/video file and prints {"text": ...} as the last stdout line.

Runs as a separate process (python -m app.whisper_worker FILE): ctranslate2/PyAV crash the whole interpreter on Windows
when loaded after lxml/Pillow/pypdf, so isolating it keeps the API server alive whatever happens here.
"""
import json
import os
import sys


def main(path: str) -> None:
    from faster_whisper import WhisperModel
    model = WhisperModel(os.getenv("WHISPER_MODEL", "base"), device="cpu", compute_type="int8")
    segs, _ = model.transcribe(path)
    sys.stdout.write("\n" + json.dumps({"text": " ".join(s.text.strip() for s in segs)}) + "\n")


def serve() -> None:
    """Long-lived mode for live dictation: load the model once, then transcribe one file path per stdin line."""
    from faster_whisper import WhisperModel
    model = WhisperModel(os.getenv("WHISPER_MODEL", "base"), device="cpu", compute_type="int8")
    sys.stdout.write(json.dumps({"ready": True}) + "\n"); sys.stdout.flush()
    for line in sys.stdin:
        path = line.strip()
        if not path:
            continue
        try:
            segs, _ = model.transcribe(path, beam_size=1, condition_on_previous_text=False)
            out = {"text": " ".join(s.text.strip() for s in segs)}
        except Exception as e:  # keep serving after a bad recording
            out = {"error": str(e)[:300]}
        sys.stdout.write(json.dumps(out) + "\n"); sys.stdout.flush()


if __name__ == "__main__":
    serve() if sys.argv[1] == "--serve" else main(sys.argv[1])
