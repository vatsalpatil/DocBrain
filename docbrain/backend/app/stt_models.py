"""Where the speech and translation models come from.

Plain multilingual Whisper is poor at Gujarati, Marathi and Hindi (word error rates of 70 to 100 percent on real speech in our tests). Models fine-tuned for one language
are far better, so each language has its own:

  gu  Gujarati  ukta-app/whisper-gujarati-ct2        Whisper small fine-tuned by IIT Madras Speech Lab (vasista22), converted to CTranslate2
  hi  Hindi     collabora/faster-whisper-medium-hindi  Whisper medium fine-tuned for Hindi (word error rate about 11 percent in our test)
  mr  Marathi   a fine-tuned small model when its address is set in DOCBRAIN_MR_MODEL, else generic large-v3
  en  English   base for dictation, small otherwise

Translation to English is done offline by NLLB-200 (distilled 1.3B, CTranslate2 int8): same answer every time, no rate limit, no key. (NLLB is licensed CC-BY-NC.)
Everything is downloaded once into HF_HOME and reused.
"""
import glob
import os
import shutil
import zipfile

# name -> (repo, repo to take tokenizer.json from or None, approx download MB)
SPECS = {
    "gu": ("ukta-app/whisper-gujarati-ct2", "Systran/faster-whisper-small", 480),
    "hi": ("collabora/faster-whisper-medium-hindi", None, 1500),
    "hi-fast": ("collabora/faster-whisper-small-hindi", None, 480),
    "mr": (os.getenv("DOCBRAIN_MR_MODEL", "Systran/faster-whisper-large-v3"), None, 3100),
}
NLLB = ("OpenNMT/nllb-200-distilled-1.3B-ct2-int8", "JustFrederik/nllb-200-distilled-600M-ct2-int8")   # model, repo that has the sentencepiece file
NLLB_CODES = {"gu": "guj_Gujr", "hi": "hin_Deva", "mr": "mar_Deva", "en": "eng_Latn", "bn": "ben_Beng", "ta": "tam_Taml", "te": "tel_Telu", "kn": "kan_Knda", "ml": "mal_Mlym",
              "pa": "pan_Guru", "ur": "urd_Arab", "ne": "npi_Deva", "fr": "fra_Latn", "de": "deu_Latn", "es": "spa_Latn", "ar": "arb_Arab"}
SPECIALIST = {"gu", "hi", "mr", "gu-medium", "mr-small"}
# Language models that exist only as a folder on this computer (CTranslate2 conversions of IIT Madras' Gujarati medium and a Marathi small model). They are not downloaded:
# put the folder in <HF_HOME>/docbrain-models/<name> (it holds model.bin, config.json, vocabulary.json, tokenizer.json, preprocessor_config.json). Without them the app uses the models above.
LOCAL_ONLY = ("gu-medium", "mr-small")


def local_dir(name: str) -> str:
    return os.path.join(_hf_home(), "docbrain-models", name)


def has_local(name: str) -> bool:
    return os.path.exists(os.path.join(local_dir(name), "model.bin"))


def _hf_home() -> str:
    return os.getenv("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface")


def _snapshot(repo: str, emit, label: str, patterns=None, mb: int = 0) -> str:
    """Folder of a Hugging Face repo, downloading it first (with progress events) when it is not on this computer yet."""
    from huggingface_hub import snapshot_download
    from huggingface_hub.utils import tqdm as hf_tqdm
    try:
        return snapshot_download(repo, allow_patterns=patterns, local_files_only=True)
    except Exception:
        pass
    last = [-1.0]

    class Bar(hf_tqdm):
        def update(self, n=1):
            r = super().update(n)
            if self.total and self.total > 5_000_000 and self.n / self.total - last[0] >= 0.01:
                last[0] = self.n / self.total
                emit({"stage": "download", "progress": round(self.n / self.total, 3), "mb": round(self.n / 1e6), "total_mb": round(self.total / 1e6), "model": label})
            return r
    return snapshot_download(repo, allow_patterns=patterns, tqdm_class=Bar)


def _fix_tokenizer(folder: str, donor: str | None, emit) -> str:
    """Some converted models ship a tokenizer.json the installed tokenizers library cannot read; the vocabulary is the same as the base model, so use the base model's file."""
    if not donor:
        return folder
    ok = os.path.join(folder, ".tokenizer_ok")
    if os.path.exists(ok):
        return folder
    src = glob.glob(os.path.join(_snapshot(donor, emit, "tokenizer", ["tokenizer.json"]), "tokenizer.json"))[0]
    out = os.path.join(_hf_home(), "docbrain-models", os.path.basename(folder.rstrip("/\\")) + "-fixed")
    if not os.path.exists(out):
        os.makedirs(out, exist_ok=True)
        for f in os.listdir(folder):
            shutil.copyfile(os.path.join(folder, f), os.path.join(out, f))
        shutil.copyfile(src, os.path.join(out, "tokenizer.json"))
    return out


def stt_path(name: str, emit=lambda e: None) -> str:
    """A faster-whisper model name (tiny, base, small, medium, large-v3...) or one of our language keys (gu, hi, mr) -> a folder or name WhisperModel can load."""
    if name in LOCAL_ONLY:
        if not has_local(name):
            raise FileNotFoundError(f"The {name} model is not installed on this computer")
        return local_dir(name)
    if name in SPECS:
        repo, donor, mb = SPECS[name]
        if repo.startswith(("http://", "https://")):     # a zip of a converted model, e.g. a GitHub release asset
            return _zip_model(repo, name, emit)
        folder = _snapshot(repo, emit, name)
        return _fix_tokenizer(folder, donor, emit)
    try:
        from faster_whisper.utils import _MODELS
        repo = _MODELS.get(name)
        return _snapshot(repo, emit, name, ["config.json", "preprocessor_config.json", "model.bin", "tokenizer.json", "vocabulary.*"]) if repo else name
    except Exception:
        return name


def _zip_model(url: str, name: str, emit) -> str:
    import httpx
    dest = os.path.join(_hf_home(), "docbrain-models", name)
    if os.path.exists(os.path.join(dest, "model.bin")):
        return dest
    os.makedirs(dest, exist_ok=True)
    tmp = dest + ".zip"
    with httpx.stream("GET", url, follow_redirects=True, timeout=600) as r:
        r.raise_for_status()
        total, got, last = int(r.headers.get("content-length", 0)), 0, -1.0
        with open(tmp, "wb") as f:
            for chunk in r.iter_bytes(1 << 20):
                f.write(chunk); got += len(chunk)
                if total and got / total - last >= 0.01:
                    last = got / total; emit({"stage": "download", "progress": round(got / total, 3), "mb": round(got / 1e6), "total_mb": round(total / 1e6), "model": name})
    with zipfile.ZipFile(tmp) as z:
        z.extractall(dest)
    os.unlink(tmp)
    return dest


NLLB_SMALL = "JustFrederik/nllb-200-distilled-600M-ct2-int8"      # about half the size, a little less accurate; used when memory is short


def nllb_paths(emit=lambda e: None, small: bool = False) -> tuple[str, str]:
    """(translator folder, sentencepiece model file)."""
    model = _snapshot(NLLB_SMALL if small else NLLB[0], emit, "translation model")
    sp = os.path.join(_snapshot(NLLB[1], emit, "translation vocabulary", ["sentencepiece.bpe.model"]), "sentencepiece.bpe.model")
    return model, sp
