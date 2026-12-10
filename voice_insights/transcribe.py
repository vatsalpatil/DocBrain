"""Speech-to-text. Local Whisper (faster-whisper) if installed, else a text sidecar."""
import os


def transcribe(audio_path: str, model: str = "base") -> str:
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sidecar = os.path.splitext(audio_path)[0] + ".txt"
        if os.path.exists(sidecar):  # offline demo / tests
            return open(sidecar, encoding="utf-8").read().strip()
        raise RuntimeError("Install faster-whisper or provide a .txt sidecar next to the audio.")
    segments, _ = WhisperModel(model, device="cpu", compute_type="int8").transcribe(audio_path)
    return " ".join(s.text.strip() for s in segments)
