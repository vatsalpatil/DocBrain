"""Turn markdown (as produced by the chat) into downloadable files: docx, xlsx, pdf, csv, md, txt, html."""
import csv
import html
import io
import re

TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
MIME = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf", "csv": "text/csv", "md": "text/markdown", "txt": "text/plain", "html": "text/html",
}


def _cells(line: str):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def blocks(md: str):
    """Yield ('h',level,text) ('p',text) ('li',text) ('table',rows) ('code',text) in order."""
    lines, i = md.splitlines(), 0
    while i < len(lines):
        ln = lines[i]
        if ln.strip().startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].strip().startswith("```"):
                j += 1
            yield "code", "\n".join(lines[i + 1:j])
            i = j + 1
        elif "|" in ln and i + 1 < len(lines) and TABLE_SEP.match(lines[i + 1]):
            rows = [_cells(ln)]
            i += 2
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append(_cells(lines[i])); i += 1
            yield "table", rows
        elif m := re.match(r"^(#{1,6})\s+(.*)", ln):
            yield "h", len(m.group(1)), m.group(2); i += 1
        elif m := re.match(r"^\s*(?:[-*+]|\d+\.)\s+(.*)", ln):
            yield "li", m.group(1); i += 1
        elif ln.strip():
            yield "p", ln.strip(); i += 1
        else:
            i += 1


def _plain(t: str) -> str:
    return re.sub(r"[*_`]+", "", t)


def tables(md: str):
    return [b[1] for b in blocks(md) if b[0] == "table"]


def to_csv(md: str) -> bytes:
    out = io.StringIO()
    w = csv.writer(out)
    t = tables(md)
    if t:
        w.writerows([[_plain(c) for c in r] for r in t[0]])
    else:
        w.writerow(["text"]); [w.writerow([_plain(b[1] if b[0] != "h" else b[2])]) for b in blocks(md) if b[0] in ("p", "li", "h")]
    return out.getvalue().encode("utf-8-sig")


def to_xlsx(md: str) -> bytes:
    import openpyxl
    from openpyxl.styles import Font
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    ts = tables(md)
    for n, rows in enumerate(ts, 1):
        ws = wb.create_sheet(f"Table {n}")
        for r in rows:
            ws.append([_num(_plain(c)) for c in r])
        for c in ws[1]:
            c.font = Font(bold=True)
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(50, max(len(str(c.value or "")) for c in col) + 2)
    if not ts:
        ws = wb.create_sheet("Answer")
        for b in blocks(md):
            if b[0] in ("p", "li", "h"):
                ws.append([_plain(b[1] if b[0] != "h" else b[2])])
        ws.column_dimensions["A"].width = 100
    buf = io.BytesIO(); wb.save(buf)
    return buf.getvalue()


def _num(s: str):
    try:
        return float(s.replace(",", "")) if re.fullmatch(r"-?[\d,]*\.?\d+", s) else s
    except ValueError:
        return s


def to_docx(md: str) -> bytes:
    import docx
    d = docx.Document()
    for b in blocks(md):
        if b[0] == "h":
            d.add_heading(_plain(b[2]), min(b[1], 4))
        elif b[0] == "li":
            d.add_paragraph(_plain(b[1]), style="List Bullet")
        elif b[0] == "p":
            d.add_paragraph(_plain(b[1]))
        elif b[0] == "code":
            d.add_paragraph(b[1]).style = "No Spacing"
        elif b[0] == "table":
            rows = b[1]
            t = d.add_table(rows=len(rows), cols=max(len(r) for r in rows), style="Table Grid")
            for i, r in enumerate(rows):
                for j, c in enumerate(r):
                    t.cell(i, j).text = _plain(c)
                    if i == 0:
                        for run in t.cell(i, j).paragraphs[0].runs:
                            run.bold = True
    buf = io.BytesIO(); d.save(buf)
    return buf.getvalue()


def to_pdf(md: str) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    st = getSampleStyleSheet()
    esc = lambda t: html.escape(_plain(t))
    story = []
    for b in blocks(md):
        if b[0] == "h":
            story.append(Paragraph(esc(b[2]), st[f"Heading{min(b[1], 3)}"]))
        elif b[0] == "li":
            story.append(Paragraph("&bull; " + esc(b[1]), st["BodyText"]))
        elif b[0] == "p":
            story.append(Paragraph(esc(b[1]), st["BodyText"]))
        elif b[0] == "code":
            story.append(Paragraph(esc(b[1]).replace("\n", "<br/>"), st["Code"]))
        elif b[0] == "table":
            rows = [[Paragraph(esc(c), st["BodyText"]) for c in r] for r in b[1]]
            t = Table(rows, repeatRows=1)
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey)]))
            story += [t, Spacer(1, 8)]
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4).build(story or [Paragraph("(empty)", st["BodyText"])])
    return buf.getvalue()


def to_html(md: str) -> bytes:
    out = []
    for b in blocks(md):
        if b[0] == "h": out.append(f"<h{b[1]}>{html.escape(_plain(b[2]))}</h{b[1]}>")
        elif b[0] == "li": out.append(f"<ul><li>{html.escape(_plain(b[1]))}</li></ul>")
        elif b[0] == "p": out.append(f"<p>{html.escape(_plain(b[1]))}</p>")
        elif b[0] == "code": out.append(f"<pre>{html.escape(b[1])}</pre>")
        else:
            out.append("<table border=1 cellpadding=4>" + "".join(
                "<tr>" + "".join(f"<{'th' if i == 0 else 'td'}>{html.escape(_plain(c))}</{'th' if i == 0 else 'td'}>" for c in r) + "</tr>"
                for i, r in enumerate(b[1])) + "</table>")
    return ("<!doctype html><meta charset=utf-8><body style='font-family:sans-serif'>" + "\n".join(out)).encode()


def build(fmt: str, content: str) -> bytes:
    return {"docx": to_docx, "xlsx": to_xlsx, "pdf": to_pdf, "csv": to_csv, "html": to_html}.get(fmt, lambda c: c.encode("utf-8"))(content)
