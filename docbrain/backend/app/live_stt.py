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
        self.status: dict = {}            # latest stage event (model download / load / transcribe), readable while another call holds the lock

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

    def warm_up(self, models: tuple = ()) -> None:
        def go():
            with self.lock:
                if not self._alive():
                    self._start()
            for m in models:                  # load the speech models dictation will need while the person is still speaking
                try:
                    self.preload(m)
                except Exception:
                    break
        threading.Thread(target=go, daemon=True).start()

    def _final(self, msg: dict) -> bool:
        return not ("stage" in msg or ("progress" in msg and "text" not in msg))

    def _wait(self, timeout: float, on_event):
        """Reads messages until the final answer, passing stage and progress events on."""
        while True:
            msg = self._next(timeout)
            if self._final(msg):
                self.status = {}
                return msg
            self.status = {k: v for k, v in msg.items() if k != "segment"}
            if on_event:
                on_event(msg)

    def _ensure_ready(self, timeout: float):
        if not self._alive():
            self._start()
        if not self.ready:  # first use of this process: wait for the default model to load (it may have to be downloaded)
            while not self._next(max(timeout, 600)).get("ready"):
                pass
            self.ready = True

    def run(self, path: str, *, language: str | None = None, task: str = "transcribe", model: str | None = None, timeout: float = 120,
            on_progress: Callable[[float], None] | None = None, on_event: Callable[[dict], None] | None = None, vad: bool = False, beam: int = 1, prompt: str | None = None) -> dict:
        """One recording -> {text, segments, language, language_probability, duration}. on_event gets download/load/transcribe events (with the segment text)."""
        req = {"path": path, "task": task, "beam": beam, **({"vad": True} if vad else {}), **({"prompt": prompt} if prompt else {}), **({"language": language} if language else {}), **({"model": model} if model else {})}
        cb = on_event or ((lambda m: on_progress(m["progress"])) if on_progress else None)
        with self.lock:
            for attempt in (0, 1):
                try:
                    self._ensure_ready(timeout)
                    self.proc.stdin.write(json.dumps(req) + "\n"); self.proc.stdin.flush()  # type: ignore[union-attr]
                    msg = self._wait(max(timeout, 600) if model not in (None, "base") else timeout, cb)   # a bigger model may download first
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

    def call(self, req: dict, timeout: float = 1800, on_event: Callable[[dict], None] | None = None) -> dict:
        """Any request the worker understands (detect, translate...). Returns its final answer."""
        with self.lock:
            for attempt in (0, 1):
                try:
                    self._ensure_ready(timeout)
                    self.proc.stdin.write(json.dumps(req, ensure_ascii=True) + "\n"); self.proc.stdin.flush()  # type: ignore[union-attr]
                    msg = self._wait(timeout, on_event)
                    if "error" in msg:
                        raise RuntimeError(msg["error"])
                    return msg
                except (queue.Empty, OSError, RuntimeError) as e:
                    if self.proc is not None:
                        try: self.proc.kill()
                        except OSError: pass
                    if attempt:
                        raise RuntimeError(f"Speech engine failed: {e}") from e
        return {}

    def preload(self, model: str, on_event: Callable[[dict], None] | None = None, timeout: float = 1800) -> None:
        """Download (if needed) and load a model now, so the first real request does not wait for it."""
        with self.lock:
            self._ensure_ready(timeout)
            self.proc.stdin.write(json.dumps({"preload": model}) + "\n"); self.proc.stdin.flush()  # type: ignore[union-attr]
            while True:
                msg = self._next(timeout)
                if "preloaded" in msg or "error" in msg:
                    self.status = {}
                    return
                self.status = {k: v for k, v in msg.items() if k != "segment"}
                if on_event:
                    on_event(msg)


live = SttWorker()
batch = SttWorker()


def warm_up() -> None:
    live.warm_up(("small", "gu", "hi-fast", "hi"))


def _live_model(language: str | None, final: bool) -> str | None:
    from . import stt_models
    # Gujarati: the tuned small model, always. The big general model (large-v3) was slightly fuller but took 40-60 s per sentence here, because loading it
    # pushes the other speech models out of memory and they all reload on the next request; a person talking to a chat box will not wait that long.
    if language == "gu":
        return "gu"                       # always the small tuned model: the tuned medium one (installed on the server) took 22 s for an 8 s sentence, the small one 5 s, and the phrase-by-phrase conversion keeps the small one accurate
    if language == "mr":
        return "mr-small" if stt_models.has_local("mr-small") else "mr"
    if language == "hi":
        return "hi-fast"                  # dictation is about speed: the small tuned Hindi model wrote every test sentence correctly in a third of the time
    return None if language in (None, "", "auto", "en") else os.getenv("WHISPER_MODEL_MULTI", "small")


def transcribe(path: str, timeout: float = 300, language: str | None = None, final: bool = False) -> str:
    """Text only, for live dictation. `language` (e.g. "hi", "gu", "en") skips detection and picks the model made for it. `final`: the sentence is finished, so use the more accurate model."""
    return live.run(path, language=language, model=_live_model(language, final), timeout=timeout, vad=True, beam=5 if final else 1).get("text", "")


def refine(path: str, language: str, timeout: float = 600) -> tuple[str, str] | None:
    """The accurate second reading of a finished dictation (in the background worker, so the next dictation is not held up): the larger tuned model for the language the draft was
    written in. -> (text, model) or None when there is no better model for it here."""
    from . import stt_models
    model = {"gu": "gu-medium" if stt_models.has_local("gu-medium") else None, "hi": "hi", "mr": "mr-small" if stt_models.has_local("mr-small") else None}.get(language)
    if not model:
        return None
    r = batch.run(path, language=language, model=model, timeout=timeout, vad=True, beam=5)
    return r.get("text", ""), model


def transcribe_auto(path: str, timeout: float = 300, final: bool = False, hint: str | None = None, sticky: bool = False, careful: bool = False) -> tuple[str, str]:
    """Language not chosen: find it first (the detector compares what the Gujarati, Hindi and English models write, because Whisper alone calls short Gujarati "Hindi"),
    then decode once with the model made for that language. -> (text, language)"""
    d: dict = {}
    try:
        d = live.call({"detect": path, **({"hint": hint, "sticky": sticky} if hint in ("gu", "hi") else {}), **({"careful": True} if careful else {})}, timeout=timeout)
        lang = d.get("language") or "en"
    except Exception:
        lang = "en"
    if lang in ("gu", "hi", "en") and d.get("whole") and (d.get("texts") or {}).get(lang, "").strip():
        return d["texts"][lang].strip(), lang             # that model already wrote the whole short recording while the language was being checked
    if lang in ("gu", "hi", "mr"):
        return transcribe(path, timeout, lang, final), lang
    r = live.run(path, language="en" if lang == "en" else None, model="small", timeout=timeout, vad=True, beam=5 if final else 1)
    return r.get("text", ""), "en" if lang == "en" else (r.get("language") or "en")


def analyze(path: str, **kw) -> dict:
    """Full result with segments and language, from the batch worker."""
    kw.setdefault("model", os.getenv("WHISPER_MODEL_MULTI", "small"))
    kw.setdefault("timeout", 1800)
    return batch.run(path, **kw)


def detect(path: str, on_event=None, careful: bool = False, thorough: bool = False) -> dict:
    """Language spoken among English, Hindi, Gujarati and Marathi: {"language", "probs", "scores"}. careful: the recording is very quiet or noisy, so Whisper's "this is English" is not believed
    (it says English for plain noise) and the models must really find words."""
    return batch.call({"detect": path, **({"careful": True} if careful else {}), **({"thorough": True} if thorough else {})}, on_event=on_event)


def translate(texts: list[str], lang: str, on_event=None, small: bool = False) -> list[str]:
    """Offline translation to English (NLLB). Same output every time, no key and no rate limit."""
    return batch.call({"translate": texts, "lang": lang, "small": small}, on_event=on_event).get("translations", texts)


def preload(model: str) -> None:
    batch.preload(model)
