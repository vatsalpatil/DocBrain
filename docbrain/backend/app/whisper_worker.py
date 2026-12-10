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


if __name__ == "__main__":
    main(sys.argv[1])
