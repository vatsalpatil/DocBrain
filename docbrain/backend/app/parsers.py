"""Read any supported file into plain text. One function per format family."""
import csv
import json
import os

DOC_EXT = {".pdf", ".doc", ".docx", ".ppt", ".pptx"}
SHEET_EXT = {".xlsx", ".xlsm", ".csv", ".tsv"}
AUDIO_EXT = {".mp3", ".wav", ".m4a"}
VIDEO_EXT = {".mp4", ".mov"}
IMAGE_EXT = {".jpg", ".jpeg", ".png"}
TEXT_EXT = {".txt", ".md", ".json"}
SUPPORTED = DOC_EXT | SHEET_EXT | AUDIO_EXT | VIDEO_EXT | IMAGE_EXT | TEXT_EXT


class UnsupportedFile(ValueError):
    pass


def _pdf(p):
    from pypdf import PdfReader
    return "\n".join((pg.extract_text() or "") for pg in PdfReader(p).pages)


def _docx(p):
    import docx
    d = docx.Document(p)
    parts = [para.text for para in d.paragraphs]
    for t in d.tables:
        parts += [" | ".join(c.text for c in r.cells) for r in t.rows]
    return "\n".join(parts)


def _pptx(p):
    from pptx import Presentation
    out = []
    for i, s in enumerate(Presentation(p).slides, 1):
        out.append(f"[Slide {i}]")
        out += [sh.text_frame.text for sh in s.shapes if sh.has_text_frame]
    return "\n".join(out)


def _sheet(p):
    ext = os.path.splitext(p)[1].lower()
    if ext in (".csv", ".tsv"):
        with open(p, newline="", encoding="utf-8-sig") as f:
            return "\n".join(" | ".join(r) for r in csv.reader(f, delimiter="\t" if ext == ".tsv" else ","))
    import openpyxl
    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
    out = []
    for ws in wb.worksheets:
        out.append(f"[Sheet {ws.title}]")
        for row in ws.iter_rows(values_only=True):
            if any(c is not None for c in row):
                out.append(" | ".join("" if c is None else str(c) for c in row))
    wb.close()
    return "\n".join(out)


def _json(p):
    return json.dumps(json.load(open(p, encoding="utf-8")), indent=1, ensure_ascii=False)


def _media(p):
    """Audio and video -> text via faster-whisper, in a child process so a native crash cannot kill the server."""
    import json
    import subprocess
    import sys
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    r = subprocess.run([sys.executable, "-m", "app.whisper_worker", p], cwd=here, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=1800, stdin=subprocess.DEVNULL,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    for line in reversed(r.stdout.strip().splitlines()):
        if line.startswith("{"):
            return json.loads(line)["text"]
    raise RuntimeError(f"Transcription failed (exit {r.returncode}): {r.stderr.strip()[-300:] or 'no output'}")


def _image(p):
    from PIL import Image
    im = Image.open(p)
    meta = f"Image {os.path.basename(p)} {im.format} {im.width}x{im.height}"
    try:
        import pytesseract
        return meta + "\n" + pytesseract.image_to_string(im)
    except Exception:  # tesseract not installed: keep metadata only
        return meta


def extract_text(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf": return _pdf(path)
    if ext == ".docx": return _docx(path)
    if ext == ".pptx": return _pptx(path)
    if ext in (".doc", ".ppt"):
        raise UnsupportedFile("Legacy .doc/.ppt: please convert to .docx/.pptx")
    if ext in SHEET_EXT: return _sheet(path)
    if ext == ".json": return _json(path)
    if ext in (".txt", ".md"): return open(path, encoding="utf-8", errors="replace").read()
    if ext in AUDIO_EXT | VIDEO_EXT: return _media(path)
    if ext in IMAGE_EXT: return _image(path)
    raise UnsupportedFile(f"Unsupported file type: {ext}")
