"""One-page-and-a-bit project overview PDF for the recruiter (screenshots come from the tutorial video frames in work/shots)."""
import os, sys
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

HERE = os.path.dirname(os.path.abspath(__file__)); SH = os.path.join(HERE, "work", "shots")
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out", "DocBrain_Project_Overview.pdf")
INK, MUTED, PURPLE, CYAN, SOFT = colors.HexColor("#14142b"), colors.HexColor("#5c5c78"), colors.HexColor("#6d5cf0"), colors.HexColor("#0fa5b8"), colors.HexColor("#f2f1ff")
H1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=22, leading=26, textColor=colors.white)
SUB = ParagraphStyle("sub", fontName="Helvetica", fontSize=10.5, leading=14, textColor=colors.HexColor("#d9d6ff"))
H2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12.5, leading=16, textColor=PURPLE, spaceBefore=7, spaceAfter=2)
P = ParagraphStyle("p", fontName="Helvetica", fontSize=9.4, leading=13, textColor=INK)
SM = ParagraphStyle("sm", parent=P, fontSize=8.4, leading=11, textColor=MUTED)
B = ParagraphStyle("b", parent=P, leftIndent=11, bulletIndent=0, spaceAfter=1.5)
TC = ParagraphStyle("tc", parent=P, fontSize=8.7, leading=11.2)
TH = ParagraphStyle("th", parent=TC, fontName="Helvetica-Bold", textColor=colors.white)
link = lambda u, t=None: f'<font color="#6d5cf0"><u><a href="{u}">{t or u}</a></u></font>'


def header(c, d):
    c.saveState(); w, h = A4
    c.setFillColor(colors.HexColor("#171433")); c.rect(0, h - 38 * mm, w, 38 * mm, fill=1, stroke=0)
    c.setFillColor(PURPLE); c.circle(w - 28 * mm, h - 8 * mm, 34 * mm, fill=1, stroke=0)
    c.setFillColor(CYAN); c.circle(w - 4 * mm, h - 38 * mm, 18 * mm, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#171433")); c.rect(0, h - 38 * mm, w, 0.2 * mm, fill=1, stroke=0)
    c.setFont("Helvetica", 7.8); c.setFillColor(MUTED); c.drawString(15 * mm, 9 * mm, "DocBrain  |  Vatsal Patil  |  github.com/vatsalpatil/DocBrain"); c.drawRightString(w - 15 * mm, 9 * mm, f"Page {d.page}")
    c.restoreState()


def shot(name, w):
    from reportlab.lib.utils import ImageReader
    iw, ih = ImageReader(os.path.join(SH, name + ".jpg")).getSize()
    return Image(os.path.join(SH, name + ".jpg"), w, w * ih / iw)


doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=44 * mm, bottomMargin=16 * mm, title="DocBrain - Project overview", author="Vatsal Patil")
S = []
S.append(Paragraph("DocBrain", ParagraphStyle("t", parent=H1, spaceAfter=2)))
# the title sits on the header band: draw it with a negative offset using a table trick
S[-1] = Spacer(1, 0)
body = []
body.append(Paragraph("What it is", H2))
body.append(Paragraph("DocBrain turns a folder of files (PDF, Word, Excel/CSV, slides, text, images, <b>audio and video</b>) into something you can talk to. You ask in plain language; it finds the answer in <i>your</i> files, "
                      "shows the steps it took, cites the source file, and returns tables, KPI cards, charts and downloads. It can also search the web, remembers what it learned, and works as an MCP tool server for Claude.", P))
body.append(Paragraph("Try it in 3 minutes", H2))
body.append(Paragraph(f"Live demo: {link('https://docbrain.laveyent.com')} &nbsp;&nbsp; Sign in with the user ID and password from my email (the demo is protected: API keys and deletion are locked).", P))
for q in ['<b>Chat</b> tab: <i>"How many employees does Hari Krishna have?"</i> (answer with KPI cards, a chart and source badges)',
          'Click <b>Add</b> under the chat box, tick <b>Jewellery Business / Sales</b>, then ask <i>"What is the gross margin of sales in 2026?"</i>',
          'Say <i>"I want to download this report"</i> to get an Excel/CSV download card',
          'Click the <b>globe</b> button and ask <i>"Search the web for Savji Dholakia"</i> (web results are added next to your files)',
          'Open <b>How it works</b> and press a tour button to watch a request travel through the system']:
    body.append(Paragraph(q, B, bulletText="•"))
body.append(Paragraph("How it answers your four areas", H2))
rows = [[Paragraph(x, TH) for x in ("Area requested", "What you can see in this project")],
        [Paragraph("<b>Raw footage / voice capture</b>", TC), Paragraph("Microphone dictation types as you speak (browser speech engine, with an automatic fallback to a local Whisper model when the browser blocks it). Audio and video files are transcribed locally with faster-whisper and become searchable. The original voice pipeline (microphone capture, Whisper, insights, text to speech) is in the same repository.", TC)],
        [Paragraph("<b>Custom / studio models</b>", TC), Paragraph("This project uses pretrained models (Whisper, hosted LLMs) and is about choosing and orchestrating them: a router ranks models per question (vision, long context, complexity), prefers free efficient ones, and fixes temperature and seed so answers repeat. It does not train models from scratch.", TC)],
        [Paragraph("<b>Voice APIs in a live environment</b>", TC), Paragraph("Deployed on a real server with a domain, HTTPS, sign-in and a persistent volume. Live streaming answers, live dictation, an MCP endpoint for Claude with browser sign-in (OAuth), usage tracking and an activity log.", TC)],
        [Paragraph("<b>Strengths and limits of AI platforms, combined</b>", TC), Paragraph("Local Whisper (private, offline) + hosted LLMs via OpenRouter (strong, rate-limited) + browser speech (instant, blocked in some browsers). Key pool with automatic failover, model fallback on empty or failed replies, answers restricted to the retrieved excerpts with sources, web search only when asked.", TC)]]
t = Table(rows, colWidths=[40 * mm, 140 * mm], repeatRows=1)
t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), PURPLE), ("BACKGROUND", (0, 1), (-1, -1), colors.white), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [SOFT, colors.white]), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                       ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#dcdaf7")), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("LEFTPADDING", (0, 0), (-1, -1), 6)]))
body.append(t)
S += body
S.append(PageBreak())
S.append(Paragraph("A look inside", H2))
cap = lambda s: Paragraph(s, SM)
grid = [[shot("chat", 72 * mm), shot("scope", 72 * mm)], [cap("Streaming answer: KPI cards, chart, table and source badges"), cap("Folder-and-file picker, then KPI cards and a chart from the exact figures")],
        [shot("web", 72 * mm), shot("how", 72 * mm)], [cap("Web search results join the answer, with links"), cap("Interactive architecture map with guided tours")],
        [shot("data", 72 * mm), shot("mcp", 72 * mm)], [cap("Any file type, nested folders, built-in viewer"), cap("Settings: connect Claude through MCP with one address")]]
g = Table(grid, colWidths=[90 * mm, 90 * mm]); g.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 1), (-1, 1), 6), ("BOTTOMPADDING", (0, 3), (-1, 3), 6), ("BOTTOMPADDING", (0, 5), (-1, 5), 2), ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2)]))
S.append(g)
S.append(Paragraph("Built with", H2))
S.append(Paragraph("FastAPI, SQLite full-text search (FTS5), faster-whisper, OpenRouter, MCP (Model Context Protocol), React, Vite, TypeScript, Tailwind CSS, Playwright and ffmpeg for the tutorial video. 72 automated backend tests. Deployed with Dokploy.", P))
S.append(Paragraph("Links", H2))
for u, t_ in [("https://github.com/vatsalpatil/DocBrain", "DocBrain on GitHub (source, README, getting-started guide)"), ("https://docbrain.laveyent.com", "Live demo"),
              ("https://dashtor.laveyent.com", "Dashtor: my personal AI dashboard maker (live)"), ("https://github.com/vatsalpatil/AutoDashMaker", "Dashtor source code (repository name: AutoDashMaker), open source")]:
    S.append(Paragraph(f"{link(u)} &nbsp;-&nbsp; {t_}", B, bulletText="•"))
S.append(Spacer(1, 4))
S.append(Paragraph("Notes: the Hari Krishna Exports knowledge base in the demo uses only public information with sources and dates; the sales and inventory data is synthetic sample data created for the demo.", SM))
doc.build(S, onFirstPage=lambda c, d: (header(c, d), (c.setFont("Helvetica-Bold", 25), c.setFillColor(colors.white), c.drawString(15 * mm, A4[1] - 18 * mm, "DocBrain"),
                                                      c.setFont("Helvetica", 10.5), c.setFillColor(colors.HexColor("#d9d6ff")), c.drawString(15 * mm, A4[1] - 25.5 * mm, "Chat with your files. Answers with sources, charts and downloads."),
                                                      c.drawString(15 * mm, A4[1] - 31.5 * mm, "Project overview for Hari Krishna Exports, Surat  |  Vatsal Patil"))),
          onLaterPages=lambda c, d: (header(c, d), c.setFont("Helvetica-Bold", 16), c.setFillColor(colors.white), c.drawString(15 * mm, A4[1] - 22 * mm, "DocBrain: inside the project")))
print(OUT)
