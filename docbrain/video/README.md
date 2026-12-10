# Tutorial video

`python make_audio.py` (narration with the Ava neural voice via edge-tts, needs internet), `python record.py` (records the real app on http://localhost:8200 with Edge + Playwright),
`python assemble.py` (joins clips and voice into `out/DocBrain_Tutorial.mp4`). Needs ffmpeg and `pip install playwright edge-tts`.
The demo app is a clean copy started with `DOCBRAIN_DB`, `DOCBRAIN_SETTINGS` and `DOCBRAIN_STATIC=frontend/dist` on port 8200 and filled with the sample data in `../samples`.
Edit the words in `narration.py`; the video length follows the narration.
