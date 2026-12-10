# Voice Insights – AI cross-platform workflow

Live-style pipeline that combines several AI platforms, each doing what it is best at:

| Stage | Tool | Fallback |
|---|---|---|
| Voice capture | `sounddevice` mic / WAV | file input |
| Speech-to-text | local Whisper (`faster-whisper`) | `.txt` sidecar |
| Insights | Claude API (summary, keywords, action items) | rule-based extractor |
| Voice delivery | `pyttsx3` TTS | skipped |

Each stage is isolated and degrades gracefully, reflecting each platform's limits
(latency, cost, availability, offline use).

## Run
```
pip install -r requirements.txt
set ANTHROPIC_API_KEY=...        # optional
python -m voice_insights --record 10 --talk
python -m voice_insights memo.wav
pytest
```

## Scope / honesty note
This repo demonstrates the integration workflow (capture → STT → LLM → Voice output).
It does not include custom-trained studio models; swap the transcription stage for a
fine-tuned model via `transcribe.py` if you have one.
