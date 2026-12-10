"""Voice capture: record from a microphone or load an existing WAV file."""
import wave


def record(seconds: float, path: str, rate: int = 16000) -> str:
    """Record mono 16-bit audio from the default mic into a WAV file."""
    try:
        import sounddevice as sd
    except ImportError:
        raise SystemExit("Recording needs: pip install sounddevice")

    try:
        data = sd.rec(int(seconds * rate), samplerate=rate, channels=1, dtype="int16")
        sd.wait()
    except sd.PortAudioError as e:
        raise SystemExit(f"No usable microphone: {e}")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())
    return path


def duration(path: str) -> float:
    with wave.open(path, "rb") as w:
        return w.getnframes() / w.getframerate()
