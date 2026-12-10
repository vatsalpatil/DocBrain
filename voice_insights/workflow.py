from .insights import analyse
from .speak import speak
from .transcribe import transcribe


def run(audio_path: str, talk: bool = False) -> dict:
    """Full live-style workflow: audio -> transcript -> insights -> (spoken) briefing."""
    transcript = transcribe(audio_path)
    result = analyse(transcript)
    result["transcript"] = transcript
    if talk:
        speak(result["summary"])
    return result
