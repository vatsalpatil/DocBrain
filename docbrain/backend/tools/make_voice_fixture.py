"""Records what the speech models write for a folder of test clips, so the language decision (app/langid.py) can be tested without any audio or model.

Usage (from docbrain/backend, with ffmpeg on the PATH):  python tools/make_voice_fixture.py CLIPS_DIR... > tests/voice_fixture.json
Clip names say the language spoken: gu*, hi*, mr*, en*; "h*" = Hindi mixed with English, "e*" = English with Indian names, "s*" = long Gujarati.
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from faster_whisper.audio import decode_audio

from app import voice, whisper_worker as W

PREFIX = {"h": "hi", "e": "en", "s": "gu", "b": "hi", "g": "gu"}


def expected(name: str) -> str:
    return name[:2] if name.startswith(("gu", "hi", "mr", "en")) else PREFIX[name[0]]


def main(dirs: list[str]) -> None:
    eng = W.Engine(lambda _m: None)
    base = eng.get("base")
    out = []
    for d in dirs:
        for p in sorted(glob.glob(os.path.join(d, "*.wav"))):
            name = os.path.basename(p)[:-4]
            w, _q = voice.conditioned_copy(p)
            a = decode_audio(w, sampling_rate=16000); os.unlink(w)
            _l, _p, allp = base.detect_language(a, language_detection_segments=1, language_detection_threshold=1.1)
            dd = dict(allp); probs = {k: float(dd.get(k, 0.0)) for k in W.SUPPORTED}; z = sum(probs.values()) or 1.0
            clip = a[: 16000 * 15]
            row = {"name": name, "expected": expected(name), "probs": {k: round(v / z, 3) for k, v in probs.items()}}
            for key, (model, lang) in {"gu": ("gu", "gu"), "hi": ("hi-fast", "hi"), "en": ("small", "en")}.items():
                row[key] = W._decode(eng.get(model), clip, {"beam": 1}, lambda _m: None, False, lang)["text"]
            out.append(row)
            print(name, file=sys.stderr, flush=True)
    sys.stdout.reconfigure(encoding="utf-8")
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
