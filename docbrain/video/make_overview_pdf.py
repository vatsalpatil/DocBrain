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
    band = 38 * mm
    c.setFillColor(colors.HexColor("#171433")); c.rect(0, h - band, w, band, fill=1, stroke=0)
    clip = c.beginPath(); clip.rect(0, h - band, w, band); c.clipPath(clip, stroke=0, fill=0)   # the soft circles stay inside the band: no hard line across them
    c.setFillColor(PURPLE); c.circle(w - 28 * mm, h - 8 * mm, 34 * mm, fill=1, stroke=0)
    c.setFillColor(CYAN); c.circle(w - 4 * mm, h - band, 18 * mm, fill=1, stroke=0)
    c.restoreState()
    c.saveState()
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
          'Open <b>Voice Lab</b>, choose <b>Hindi</b>, <b>Gujarati</b> or <b>Marathi</b>, upload one of the sample recordings and press <b>Analyse voice</b> (about a minute the first time)',
          'Open <b>How it works</b> and press a tour button to watch a request travel through the system']:
    body.append(Paragraph(q, B, bulletText="•"))
body.append(Paragraph("How it answers your four areas", H2))
rows = [[Paragraph(x, TH) for x in ("Area requested", "What you can see in this project")],
        [Paragraph("<b>Raw footage / voice capture</b>", TC), Paragraph("Microphone dictation types as you speak, in English, Hindi, Gujarati or Marathi (browser speech engine, with an automatic fallback to a local Whisper model when the browser blocks it). Audio and video files are transcribed locally with faster-whisper and become searchable. The Voice Lab adds Hindi, Gujarati and Marathi transcripts with English translation, and the tone, emotion and sentiment of the voice.", TC)],
        [Paragraph("<b>Custom / studio models</b>", TC), Paragraph("This project uses pretrained models (Whisper, hosted LLMs) and is about choosing and orchestrating them: a router ranks models per question (vision, long context, complexity), prefers free efficient ones, and fixes temperature and seed so answers repeat. It does not train models from scratch.", TC)],
        [Paragraph("<b>Voice APIs in a live environment</b>", TC), Paragraph("Deployed on a real server with a domain, HTTPS, sign-in and a persistent volume. Live streaming answers, live dictation, an MCP endpoint for Claude with browser sign-in (OAuth), usage tracking and an activity log.", TC)],
        [Paragraph("<b>Strengths and limits of AI platforms, combined</b>", TC), Paragraph("Local Whisper (private, offline) + hosted LLMs via OpenRouter (strong, rate-limited) + browser speech (instant, blocked in some browsers). Key pool with automatic failover, model fallback on empty or failed replies, answers restricted to the retrieved excerpts with sources, web search only when asked.", TC)]]
t = Table(rows, colWidths=[40 * mm, 140 * mm], repeatRows=1)
t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), PURPLE), ("BACKGROUND", (0, 1), (-1, -1), colors.white), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [SOFT, colors.white]), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                       ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#dcdaf7")), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("LEFTPADDING", (0, 0), (-1, -1), 6)]))
body.append(t)
S += body
S.append(Paragraph("Built with", H2))
S.append(Paragraph("FastAPI, SQLite full-text search (FTS5), faster-whisper, OpenRouter, MCP (Model Context Protocol), React, Vite, TypeScript, Tailwind CSS, Playwright and ffmpeg for the tutorial video. 72 automated backend tests. Deployed with Dokploy.", P))
S.append(Paragraph("Links", H2))
for u, t_ in [("https://github.com/vatsalpatil/DocBrain", "DocBrain on GitHub (source, README, getting-started guide)"), ("https://docbrain.laveyent.com", "Live demo")]:
    S.append(Paragraph(f"{link(u)} &nbsp;-&nbsp; {t_}", B, bulletText="•"))
S.append(Spacer(1, 4))
S.append(Paragraph("Notes: the Hari Krishna Exports knowledge base in the demo uses only public information with sources and dates; the sales and inventory data is synthetic sample data created for the demo.", SM))
S.append(PageBreak())
S.append(Paragraph("A look inside <font size=8.5 color='#5c5c78'>(frames from the tutorial video, with what each shows)</font>", H2))
NT = ParagraphStyle("nt", parent=P, fontSize=9, leading=12.2, leftIndent=10, bulletIndent=0, textColor=INK)
IT = ParagraphStyle("it", parent=P, fontName="Helvetica-Bold", fontSize=11, leading=14, textColor=PURPLE, spaceBefore=5, spaceAfter=1)
SHOTS = [
    ("chat", "1. Ask in plain language",
     'I asked: <i>"How many employees does Hari Krishna have, and how much does it produce per month?"</i> DocBrain searched the 51 files in the demo, found the right one, and wrote the answer.',
     ["<b>KPI cards</b> pull out the headline numbers (about 8,000 employees; more than 40,000 carats a month).", "A <b>chart</b> is built from the same figures, and every fact ends with a <b>source badge</b> naming the file it came from.",
      "The facts come from public sources and are labelled with their source and date."]),
    ("steps", "2. Watch it think",
     "Before the answer appears, DocBrain shows the steps it takes. This is also what stops it from guessing: it only answers from the text it finds.",
     ["<b>Understanding your question:</b> key words are picked out and typos repaired.", "<b>Searching your documents:</b> here, only the 5 files in the folder I chose.",
      "<b>Reading the best matches</b> (it names the files) and then <b>writing the answer</b>."]),
    ("scope", "3. Limit it to chosen folders, get exact figures",
     'The chip under the chat box says <b>Jewellery Business / Sales</b>: I picked that folder from a tree of all folders, so the answer uses only those files. I asked <i>"What is the gross margin of sales in 2026?"</i>',
     ["Gross margin <b>26.3%</b> on revenue of INR 2,408,400,360, shown as KPI cards and a bar chart of revenue, cost of goods and gross profit.", "The bullets repeat each number with its source file. The sales data is synthetic sample data made for the demo."]),
    ("web", "4. Web search next to your own files",
     'I switched on the <b>globe</b> button and asked <i>"Search the web for Savji Dholakia and what he is known for"</i>. Web results are added to what the files say.',
     ["Web facts show the site as a badge (for example en.wikipedia.org); facts from the company files show the file name.", "The pages used are linked under the answer. The web is searched only when you ask, and only the search words leave the server."]),
    ("data", "5. Any file type, in folders, with a built-in viewer",
     "The Data sources tab holds the files in nested folders. Opening a file shows it in its original form: tables for Excel and CSV, slides, PDFs, images, and players for audio and video.",
     ["Supported: PDF, Word, PowerPoint, Excel/CSV, JSON, text, images, audio and video (up to 50 MB each).", "Audio and video are transcribed locally with Whisper, so their speech becomes searchable text too."]),
    ("voice", "6. Voice Lab: Hindi, Gujarati, Marathi and English",
     "Record or upload a voice and pick the language. This is a Gujarati review: DocBrain wrote the words in Gujarati script, translated each line to English underneath, and measured how it was said. The timeline shows energy (solid line) and pleasantness (dashed line), with the emotion of each sentence in colour.",
     ["Transcription uses Whisper in the background; the AI model tidies the spelling, translates to English and scores the sentiment of the words.", "The report is saved to the library, so it is searchable and you can chat about it. Reports export to Markdown, Word and PDF."]),
    ("tone", "7. Tone of voice, and where it clashes with the words",
     "A Hindi customer-call recording. The emotion changes through the call (neutral, then sad, then excited), and the orange box points out a place where the words are positive but the voice sounds low and flat: \"everything is fine, I have no complaints\".",
     ["The tone is measured from pitch, loudness, pace and pauses against this speaker's own average, then combined with the meaning of the words.", "It is an estimate from the audio, not a clinical measure, and the report says so. A summary, key points and action items come with it."]),
    ("memory", "8. It learns, and you stay in control",
     "After a good answer DocBrain keeps a short dated note (question, answer, sources) so related questions in a new chat start from what it already found. Settings shows every note and lets you delete one, delete all, or switch memory off.",
     ["Each note says where it came from (your documents or the web) and how often it was used.", "A <b>Data &amp; activity</b> page beside it shows what is stored (files, folders, storage) and a log of questions, web searches and uploads that can be switched off or cleared."]),
    ("mcp", "9. Connect Claude (MCP)",
     "DocBrain is also a tool server for other AI apps through the Model Context Protocol. Settings has the address and ready-to-copy commands for Claude Code and Claude Desktop.",
     ["The app opens a sign-in page in the browser once; after that Claude can search and ask the documents directly.", "Nine tools are offered, including search, read, ask, web search and memory search. The address here shows my local test copy; the live one is https://docbrain.laveyent.com/mcp."]),
    ("how", "10. A living map of the system",
     "The <b>How it works</b> tab draws the architecture. The tour buttons (Ask a question, Add a file, Search the web, Connect an app, Learn from answers) light up the path a request takes, one step at a time, with a short explanation of each step.",
     ["Here the <b>Ask a question</b> tour has reached the Search engine after the Ask API.", "It is a quick way to see how the chat, the search index, the model router and the memory fit together."]),
]
for key, title, ctx, notes in SHOTS:
    S.append(KeepTogether([Paragraph(title, IT), shot(key, 130 * mm), Spacer(1, 2), Paragraph(ctx, P)] + [Paragraph(n, NT, bulletText="•") for n in notes] + [Spacer(1, 3)]))
doc.build(S, onFirstPage=lambda c, d: (header(c, d), (c.setFont("Helvetica-Bold", 25), c.setFillColor(colors.white), c.drawString(15 * mm, A4[1] - 18 * mm, "DocBrain"),
                                                      c.setFont("Helvetica", 10.5), c.setFillColor(colors.HexColor("#d9d6ff")), c.drawString(15 * mm, A4[1] - 25.5 * mm, "Chat with your files. Answers with sources, charts and downloads."),
                                                      c.drawString(15 * mm, A4[1] - 31.5 * mm, "Project overview for Hari Krishna Exports, Surat  |  Vatsal Patil"))),
          onLaterPages=lambda c, d: (header(c, d), c.setFont("Helvetica-Bold", 16), c.setFillColor(colors.white), c.drawString(15 * mm, A4[1] - 22 * mm, "DocBrain: inside the project")))
print(OUT)
