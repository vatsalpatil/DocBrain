"""Persistent speech-to-text workers.

A Whisper model takes seconds to load, so it is loaded once in a child process (see whisper_worker: a native crash must not take the API down) and reused.
Two workers run side by side so a long analysis never blocks live dictation:
  live   - quick dictation chunks (small, fast model)
  batch  - full recordings in the Voice Lab (multilingual model, with progress)
Each restarts itself if it dies.
"""
import json
import os
import queue
import subprocess
import sys
import threading
from typing import Callable

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class SttWorker:
    def __init__(self):
        self.lock = threading.Lock()
        self.proc: subprocess.Popen | None = None
        self.lines: "queue.Queue[str]" = queue.Queue()
        self.ready = False

    @staticmethod
    def _reader(p: subprocess.Popen, q: "queue.Queue[str]") -> None:
        for line in p.stdout:  # type: ignore[union-attr]
            q.put(line)
        q.put("")  # EOF marker: the process ended

    def _start(self) -> None:
        self.lines, self.ready = queue.Queue(), False
        self.proc = subprocess.Popen([sys.executable, "-m", "app.whisper_worker", "--serve"], cwd=_HERE, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", bufsize=1,
                                     env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        threading.Thread(target=self._reader, args=(self.proc, self.lines), daemon=True).start()

    def _alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def _next(self, timeout: float) -> dict:
        while True:
            line = self.lines.get(timeout=timeout)
            if line == "":
                raise RuntimeError("speech worker stopped")
            if line.startswith("{"):
                return json.loads(line)

    def warm_up(self) -> None:
        def go():
            with self.lock:
                if not self._alive():
                    self._start()
        threading.Thread(target=go, daemon=True).start()

    def run(self, path: str, *, language: str | None = None, task: str = "transcribe", model: str | None = None, timeout: float = 120,
            on_progress: Callable[[float], None] | None = None) -> dict:
        """One recording -> {text, segments, language, language_probability, duration}."""
        req = {"path": path, "task": task, **({"language": language} if language else {}), **({"model": model} if model else {})}
        with self.lock:
            for attempt in (0, 1):
                if not self._alive():
                    self._start()
                try:
                    if not self.ready:  # first use of this process: wait for the default model to load (it may have to be downloaded)
                        while not self._next(max(timeout, 600)).get("ready"):
                            pass
                        self.ready = True
                    self.proc.stdin.write(json.dumps(req) + "\n"); self.proc.stdin.flush()  # type: ignore[union-attr]
                    while True:
                        msg = self._next(max(timeout, 600) if model not in (None, "base") else timeout)  # a bigger model may download first
                        if "progress" in msg:
                            if on_progress:
                                on_progress(msg["progress"])
                            continue
                        if "error" in msg:
                            raise RuntimeError(msg["error"])
                        return msg
                except (queue.Empty, OSError, RuntimeError) as e:
                    if self.proc is not None:
                        try: self.proc.kill()
                        except OSError: pass
                    if attempt:
                        raise RuntimeError(f"Transcription failed: {e}") from e
        return {}


live = SttWorker()
batch = SttWorker()


def warm_up() -> None:
    live.warm_up()


def transcribe(path: str, timeout: float = 120, language: str | None = None) -> str:
    """Text only, for live dictation. `language` (e.g. "hi", "gu", "en") skips detection and picks the multilingual model for non-English."""
    model = None if language in (None, "", "auto", "en") else os.getenv("WHISPER_MODEL_MULTI", "small")
    return live.run(path, language=language, model=model, timeout=timeout).get("text", "")


def analyze(path: str, **kw) -> dict:
    """Full result with segments and language, from the batch worker."""
    kw.setdefault("model", os.getenv("WHISPER_MODEL_MULTI", "small"))
    kw.setdefault("timeout", 1800)
    return batch.run(path, **kw)
