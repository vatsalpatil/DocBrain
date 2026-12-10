"""Structured previews of stored documents for the in-app viewer.

Built from the original upload when we still have it, else from the extracted text.
Native types (pdf, image, audio, video) are shown by the browser itself via /file, so only text is returned here.
"""
import csv
import json
import os
import re

MAX_ROWS, MAX_COLS = 500, 40
NATIVE = {"pdf": "pdf", "png": "image", "jpg": "image", "jpeg": "image", "mp3": "audio", "wav": "audio", "m4a": "audio",
          "mp4": "video", "mov": "video"}


def _clip(rows):
    return [[("" if c is None else str(c)) for c in r[:MAX_COLS]] for r in rows[:MAX_ROWS]]


def _sheets_from_file(path, kind):
    if kind in ("csv", "tsv"):
        with open(path, newline="", encoding="utf-8-sig") as f:
            return [{"name": os.path.basename(path), "rows": _clip(list(csv.reader(f, delimiter="\t" if kind == "tsv" else ",")))}]
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        return [{"name": ws.title, "rows": _clip([r for r in ws.iter_rows(values_only=True) if any(c is not None for c in r)])} for ws in wb.worksheets]
    finally:
        wb.close()


def _sheets_from_text(text):
    sheets, cur = [], None
    for ln in text.splitlines():
        if m := re.match(r"^\[Sheet (.*)\]$", ln):
            cur = {"name": m.group(1), "rows": []}; sheets.append(cur)
        elif " | " in ln or cur is not None:
            if cur is None:
                cur = {"name": "Sheet 1", "rows": []}; sheets.append(cur)
            cur["rows"].append(ln.split(" | "))
    for s in sheets:
        s["rows"] = _clip(s["rows"])
    return sheets


def _docx_markdown(path):
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    d, out = docx.Document(path), []
    for el in d.element.body.iterchildren():
        if el.tag.endswith("}p"):
            p = Paragraph(el, d)
            t = p.text.strip()
            if not t:
                continue
            st = (p.style.name or "").lower() if p.style is not None else ""
            if st == "title": out.append(f"# {t}")
            elif st.startswith("heading"): out.append("#" * min(6, int(re.sub(r"\D", "", st) or 1) + 1) + f" {t}")
            elif "list" in st: out.append(f"- {t}")
            else: out.append(t)
        elif el.tag.endswith("}tbl"):
            rows = [[c.text.strip().replace("|", "/") for c in r.cells] for r in Table(el, d).rows]
            if rows:
                out.append("\n".join(["| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(rows[0])] + ["| " + " | ".join(r) + " |" for r in rows[1:]]))
    return "\n\n".join(out)


def _slides_from_file(path):
    from pptx import Presentation
    out = []
    for i, s in enumerate(Presentation(path).slides, 1):
        title = s.shapes.title.text_frame.text if s.shapes.title is not None and s.shapes.title.has_text_frame else f"Slide {i}"
        body = [sh.text_frame.text for sh in s.shapes if sh.has_text_frame and sh is not s.shapes.title and sh.text_frame.text.strip()]
        tables = [[[c.text for c in r.cells] for r in sh.table.rows] for sh in s.shapes if sh.has_table]
        notes = s.notes_slide.notes_text_frame.text if s.has_notes_slide else ""
        out.append({"n": i, "title": title, "text": [ln for b in body for ln in b.splitlines() if ln.strip()], "tables": tables, "notes": notes})
    return out


def _slides_from_text(text):
    out, cur = [], None
    for ln in text.splitlines():
        if m := re.match(r"^\[Slide (\d+)\]$", ln):
            cur = {"n": int(m.group(1)), "title": f"Slide {m.group(1)}", "text": [], "tables": [], "notes": ""}; out.append(cur)
        elif cur is not None and ln.strip():
            cur["text"].append(ln)
    for s in out:
        if s["text"]:
            s["title"] = s["text"][0]
    return out


def build(doc: dict, path: str | None) -> dict:
    kind, text = doc["kind"], doc["text"] or ""
    base = {"id": doc["id"], "name": doc["name"], "kind": kind, "has_original": bool(path), "text": text[:200_000],
            "truncated": len(text) > 200_000}
    try:
        if kind in NATIVE:
            return {**base, "type": NATIVE[kind]}
        if kind in ("csv", "tsv", "xlsx", "xlsm"):
            return {**base, "type": "table", "sheets": _sheets_from_file(path, kind) if path else _sheets_from_text(text)}
        if kind == "pptx":
            return {**base, "type": "slides", "slides": _slides_from_file(path) if path else _slides_from_text(text)}
        if kind == "docx":
            return {**base, "type": "markdown", "content": _docx_markdown(path) if path else text}
        if kind == "md":
            return {**base, "type": "markdown", "content": text}
        if kind == "json":
            return {**base, "type": "json", "content": text}
    except Exception as e:  # a corrupt original should not break the viewer: fall back to the stored text
        return {**base, "type": "text", "content": text, "note": f"Could not render the original ({type(e).__name__}); showing extracted text."}
    return {**base, "type": "text", "content": text}
