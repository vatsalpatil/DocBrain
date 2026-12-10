"""Persistent speech-to-text worker for live dictation.

The Whisper model is loaded once in a child process (same isolation reason as whisper_worker: a native crash must not take the API down)
and reused, so each dictation chunk costs about a second instead of reloading the model every time. It restarts itself if it dies.
"""
import json
import os
import queue
import subprocess
import sys
import threading

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_lock = threading.Lock()
_proc: subprocess.Popen | None = None
_lines: "queue.Queue[str]" = queue.Queue()
_ready = False


def _reader(p: subprocess.Popen, q: "queue.Queue[str]") -> None:
    for line in p.stdout:  # type: ignore[union-attr]
        q.put(line)
    q.put("")  # EOF marker: the process ended


def _start() -> None:
    global _proc, _lines, _ready
    _lines, _ready = queue.Queue(), False
    _proc = subprocess.Popen([sys.executable, "-m", "app.whisper_worker", "--serve"], cwd=_HERE, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", bufsize=1,
                             env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    threading.Thread(target=_reader, args=(_proc, _lines), daemon=True).start()


def _alive() -> bool:
    return _proc is not None and _proc.poll() is None


def _next_json(timeout: float) -> dict:
    while True:
        line = _lines.get(timeout=timeout)
        if line == "":
            raise RuntimeError("speech worker stopped")
        if line.startswith("{"):
            return json.loads(line)


def warm_up() -> None:
    """Start loading the model in the background (called when the user taps the mic)."""
    def go():
        with _lock:
            if not _alive():
                _start()
    threading.Thread(target=go, daemon=True).start()


def transcribe(path: str, timeout: float = 120) -> str:
    global _ready
    with _lock:
        for attempt in (0, 1):
            if not _alive():
                _start()
            try:
                if not _ready:  # first use of this process: wait for the model to finish loading
                    while not _next_json(timeout).get("ready"):
                        pass
                    _ready = True
                _proc.stdin.write(path + "\n"); _proc.stdin.flush()  # type: ignore[union-attr]
                msg = _next_json(timeout)
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("text", "")
            except (queue.Empty, OSError, RuntimeError) as e:
                if _proc is not None:
                    try: _proc.kill()
                    except OSError: pass
                if attempt:
                    raise RuntimeError(f"Transcription failed: {e}") from e
        return ""
