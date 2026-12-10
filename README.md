# Voice Insights – AI cross-platform workflow

> **Looking for DocBrain** (chat with your files, MCP, web search)? It lives in [`docbrain/`](docbrain/README.md). Quick start: `git clone` this repo, then `cd docbrain && python run.py`.


Live-style pipeline that combines several AI platforms, each doing what it is best at:

| Stage | Tool | Fallback |
|---|---|---|
| Voice capture | `sounddevice` mic / WAV | file input |
| Speech-to-text | local Whisper (`faster-whisper`) | `.txt` sidecar |
| Insights | Ollama (free, local) or Claude API | rule-based extractor |
| Voice delivery | `pyttsx3` TTS | skipped |

Each stage is isolated and degrades gracefully, reflecting each platform's limits
(latency, cost, availability, offline use).

## Run
```
pip install -r requirements.txt
set USE_OLLAMA=1              # free local LLM (needs Ollama running)
set ANTHROPIC_API_KEY=...        # optional paid alternative
python -m voice_insights --record 10 --talk
python -m voice_insights memo.wav
pytest
```

## Scope / honesty note
This repo demonstrates the integration workflow (capture → STT → LLM → Voice output).
It does not include custom-trained studio models; swap the transcription stage for a
fine-tuned model via `transcribe.py` if you have one.

## Test status
- Unit tests (`pytest`, CI): offline rules, Claude + Ollama backends (mocked), fallback, CLI.
- Verified manually on Windows: real Whisper (CPU) transcription of synthesized speech, `--talk` TTS.
- Not verified: live microphone capture (no input device on the dev machine), live Ollama/Claude calls.
