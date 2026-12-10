"""Generate sample projects (folders + files of many formats) and optionally upload them into a running DocBrain.

    python samples/make_samples.py            # just create the files under samples/projects/
    python samples/make_samples.py --upload   # also create the folder tree in DocBrain and upload everything
    python samples/make_samples.py --regenerate   # rebuild the files even if they exist
"""
import csv
import json
import os
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "projects")
API = os.environ.get("DOCBRAIN_API", "http://localhost:8000")


def path(*p):
    full = os.path.join(ROOT, *p)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    return full


def write(p, text):
    open(p, "w", encoding="utf-8", newline="").write(text)


def make_pdf(p, lines):
    esc = lambda t: t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = "BT /F1 12 Tf 50 780 Td 16 TL " + " ".join(f"({esc(l)}) Tj T*" for l in lines) + " ET"
    objs = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
            "<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
            f"<</Length {len(stream)}>>stream\n{stream}\nendstream", "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out)); out += f"{i} 0 obj\n{o}\nendobj\n".encode()
    x = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode() + "".join(f"{o:010d} 00000 n \n" for o in offs).encode()
    out += f"trailer<</Size {len(objs) + 1}/Root 1 0 R>>\nstartxref\n{x}\n%%EOF".encode()
    open(p, "wb").write(out)


def build():
    import docx, openpyxl
    from pptx import Presentation
    from PIL import Image, ImageDraw

    # ---------- Project 1: Jewellery Business ----------
    P = "Jewellery Business"
    rows = [["month", "city", "product", "units", "revenue_inr"]]
    data = [("Jan", "Surat", "Diamond ring", 42, 1260000), ("Jan", "Mumbai", "Gold chain", 65, 975000),
            ("Feb", "Surat", "Emerald pendant", 30, 720000), ("Feb", "Delhi", "Diamond ring", 38, 1140000),
            ("Mar", "Mumbai", "Ruby bracelet", 25, 625000), ("Mar", "Surat", "Gold chain", 80, 1200000),
            ("Apr", "Delhi", "Emerald pendant", 22, 528000), ("Apr", "Surat", "Diamond ring", 55, 1650000),
            ("May", "Mumbai", "Gold chain", 70, 1050000), ("May", "Delhi", "Ruby bracelet", 31, 775000)]
    rows += [list(r) for r in data]
    with open(path(P, "Sales", "sales_2026.csv"), "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)

    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Stock"
    ws.append(["sku", "item", "carat", "in_stock", "reorder_level", "supplier"])
    for r in [("DR-101", "Diamond ring", 1.2, 14, 10, "Shree Gems"), ("GC-220", "Gold chain", 0, 40, 25, "Mehta Bullion"),
              ("EP-330", "Emerald pendant", 2.0, 6, 8, "Jaipur Stones"), ("RB-440", "Ruby bracelet", 3.5, 9, 6, "Jaipur Stones")]:
        ws.append(list(r))
    ws2 = wb.create_sheet("Suppliers"); ws2.append(["supplier", "city", "lead_time_days"])
    for r in [("Shree Gems", "Surat", 3), ("Mehta Bullion", "Mumbai", 2), ("Jaipur Stones", "Jaipur", 7)]:
        ws2.append(list(r))
    wb.save(path(P, "Sales", "inventory.xlsx"))

    d = docx.Document(); d.add_heading("Q1-Q2 Performance Report", 0)
    d.add_paragraph("Hari Krishna style export performance summary for the Surat showroom network.")
    d.add_heading("Highlights", 1)
    for t in ["Total revenue crossed INR 10.9 million across Jan-May.", "Diamond rings are the top revenue product.",
              "Surat is the strongest city, followed by Mumbai.", "Emerald pendants are below reorder level and need restocking."]:
        d.add_paragraph(t, style="List Bullet")
    t = d.add_table(rows=3, cols=3, style="Table Grid")
    for i, r in enumerate([("City", "Revenue (INR)", "Share"), ("Surat", "4,830,000", "44%"), ("Mumbai", "2,650,000", "24%")]):
        for j, c in enumerate(r): t.cell(i, j).text = c
    d.save(path(P, "Reports", "performance_report.docx"))

    prs = Presentation(); s = prs.slides.add_slide(prs.slide_layouts[0])
    s.shapes.title.text = "Board Update"; s.placeholders[1].text = "Jewellery Business - May 2026"
    for title, pts in [("Growth", ["Revenue up 18% over the first quarter", "Diamond rings drive 41% of sales"]),
                       ("Risks", ["Emerald stock is low", "Supplier lead time for Jaipur is 7 days"]),
                       ("Plan", ["Reorder emeralds this week", "Open a second Delhi counter in Q3"])]:
        sl = prs.slides.add_slide(prs.slide_layouts[1]); sl.shapes.title.text = title
        sl.placeholders[1].text = "\n".join(pts)
    prs.save(path(P, "Reports", "board_update.pptx"))

    make_pdf(path(P, "Contracts", "export_contract.pdf"), [
        "EXPORT SUPPLY CONTRACT", "", "Seller: Surat Gems Pvt Ltd   Buyer: Dubai Jewels LLC",
        "Goods: 500 polished diamonds, total 120 carats.", "Price: USD 84,000 payable by letter of credit.",
        "Delivery: within 21 days of order confirmation, shipped via Mumbai airport.",
        "Penalty: 1 percent per week for late delivery, capped at 5 percent.", "Governing law: India. Signed on 12 May 2026."])
    write(path(P, "Notes", "ideas.md"), "# Product ideas\n\n- Lab-grown diamond line for budget buyers\n- Festive gold chain bundle for Diwali\n"
          "- Online try-on using photos\n\n## Open questions\n\n1. Which supplier gives the best price on emeralds?\n2. Should Delhi get its own stock?\n")
    im = Image.new("RGB", (640, 260), "#fff7e6"); dr = ImageDraw.Draw(im)
    dr.text((20, 30), "PRICE LIST - SUMMER 2026", fill="black")
    for i, l in enumerate(["Diamond ring ........ INR 30,000", "Gold chain ........... INR 15,000", "Emerald pendant ..... INR 24,000", "Ruby bracelet ........ INR 25,000"]):
        dr.text((20, 80 + i * 35), l, fill="black")
    im.save(path(P, "Notes", "price_list.png"))

    # ---------- Project 2: HR Hiring ----------
    H = "HR Hiring"
    with open(path(H, "candidates.csv"), "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["name", "role", "years_experience", "skills", "status"],
            ["Asha Patel", "AI Engineer", 3, "Python;FastAPI;Whisper", "shortlisted"], ["Ravi Shah", "Data Analyst", 2, "SQL;Excel;PowerBI", "interview"],
            ["Neha Joshi", "AI Engineer", 5, "PyTorch;LLMs;RAG", "offer"], ["Karan Mehta", "Frontend Developer", 4, "React;TypeScript;Tailwind", "shortlisted"]])
    d = docx.Document(); d.add_heading("Job Description: AI Engineer", 0)
    d.add_paragraph("We need an engineer who can combine voice capture, speech models and LLM APIs into reliable live workflows.")
    for t in ["Build voice pipelines with Whisper and TTS", "Integrate OpenRouter and other model APIs", "Ship dashboards in React and TypeScript"]:
        d.add_paragraph(t, style="List Bullet")
    d.save(path(H, "job_description.docx"))
    write(path(H, "interview_notes.txt"), "Interview notes - Neha Joshi\nStrong on retrieval augmented generation and evaluation.\n"
          "Weaker on frontend. Recommended: offer with a 3 month review.\nAction: send offer letter by Friday.\n")
    write(path(H, "policy.json"), json.dumps({"probation_months": 3, "notice_period_days": 30, "leave": {"casual": 12, "sick": 8, "earned": 15}}, indent=2))

    # ---------- Project 3: Study Notes / C Programming ----------
    C = os.path.join("Study Notes", "C Programming")
    write(path(C, "functions_notes.md"), "# Functions in C\n\nA function has a declaration, a definition and calls.\n\n"
          "- **Declaration**: tells the compiler the name, return type and parameters.\n- **Definition**: the body that does the work.\n"
          "- **Call**: transfers control to the function and returns a value.\n\nUse `void` when nothing is returned.\n")
    with open(path(C, "quiz.csv"), "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["question", "answer", "marks"], ["What keyword means no return value?", "void", 1],
            ["Where is a function declared before use?", "prototype", 2], ["What does return do?", "ends the function and gives back a value", 2]])
    # spoken voice memo
    wav = path(P, "Notes", "voice_memo.wav")
    subprocess.run([sys.executable, "-c", "import pyttsx3,sys;e=pyttsx3.init();e.save_to_file('Reminder. Call the Jaipur supplier about emerald stock and confirm the Dubai shipment by Friday.',sys.argv[1]);e.runAndWait()", wav], check=False)


def all_formats():
    """One file of every supported format, in 'All Formats'. Media is made with ffmpeg."""
    import shutil
    import docx, openpyxl
    from pptx import Presentation
    from PIL import Image, ImageDraw
    A = "All Formats"
    memo = path("Jewellery Business", "Notes", "voice_memo.wav")
    write(path(A, "plain.txt"), "Plain text sample. The Surat warehouse holds 1,200 diamonds and 340 gold chains.\n")
    write(path(A, "readme.md"), "# Markdown sample\n\n| Item | Qty |\n|---|---|\n| Diamond | 1200 |\n| Gold chain | 340 |\n")
    write(path(A, "config.json"), json.dumps({"warehouse": "Surat", "stock": {"diamonds": 1200, "gold_chains": 340}}, indent=2))
    write(path(A, "table.csv"), "city,orders\nSurat,120\nMumbai,90\nDelhi,75\n")
    write(path(A, "table.tsv"), "city\torders\nSurat\t120\nMumbai\t90\nDelhi\t75\n")
    wb = openpyxl.Workbook(); wb.active.append(["city", "orders"]); [wb.active.append(r) for r in (("Surat", 120), ("Mumbai", 90), ("Delhi", 75))]
    wb.save(path(A, "table.xlsx"))
    d = docx.Document(); d.add_heading("Word sample", 1); d.add_paragraph("Quarterly orders: Surat 120, Mumbai 90, Delhi 75."); d.save(path(A, "document.docx"))
    prs = Presentation(); sl = prs.slides.add_slide(prs.slide_layouts[1]); sl.shapes.title.text = "PowerPoint sample"
    sl.placeholders[1].text = "Orders by city\nSurat leads with 120"; prs.save(path(A, "slides.pptx"))
    make_pdf(path(A, "document.pdf"), ["PDF sample", "", "Orders: Surat 120, Mumbai 90, Delhi 75.", "Warehouse stock is healthy."])
    im = Image.new("RGB", (480, 200), "#e8f4ff"); ImageDraw.Draw(im).text((20, 80), "ORDERS: SURAT 120  MUMBAI 90  DELHI 75", fill="black")
    im.save(path(A, "image.png")); im.save(path(A, "image.jpg")); im.save(path(A, "image.jpeg"))
    ff = shutil.which("ffmpeg")
    if ff and os.path.exists(memo):
        run = lambda *a: subprocess.run([ff, "-y", "-loglevel", "error", *a], check=False)
        shutil.copyfile(memo, path(A, "voice.wav"))
        run("-i", memo, path(A, "voice.mp3"))
        run("-i", memo, "-c:a", "aac", path(A, "voice.m4a"))
        for ext in ("mp4", "mov"):  # 3 second test video with the spoken memo as its sound track
            run("-f", "lavfi", "-i", "testsrc=size=320x240:rate=10:duration=6", "-i", memo, "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", path(A, f"video.{ext}"))
    else:
        print("ffmpeg or the voice memo is missing: skipped mp3/m4a/mp4/mov")


def call(method, url, body=None):
    req = urllib.request.Request(API + url, json.dumps(body).encode() if body is not None else None, {"Content-Type": "application/json"}, method=method)
    return json.load(urllib.request.urlopen(req, timeout=300))


def upload():
    folders = {f"{f['parent_id']}/{f['name']}": f["id"] for f in call("GET", "/api/folders")}
    have = {(d["name"], d["folder_id"]) for d in call("GET", "/api/documents")}  # skip what is already uploaded
    n = 0
    for dirpath, _, files in sorted(os.walk(ROOT)):
        rel = os.path.relpath(dirpath, ROOT)
        parent = None
        if rel != ".":
            for part in rel.split(os.sep):
                key = f"{parent}/{part}"
                if key not in folders:
                    folders[key] = call("POST", "/api/folders", {"name": part, "parent_id": parent})["id"]
                parent = folders[key]
        for name in sorted(files):
            if (name, parent) in have:
                print("skip", os.path.join(rel, name), "(already there)"); continue
            cmd = ["curl", "-s", "-F", f"file=@{os.path.join(dirpath, name)}"] + (["-F", f"folder_id={parent}"] if parent else []) + [API + "/api/upload"]
            res = subprocess.run(cmd, capture_output=True, text=True).stdout
            print(("OK  " if '"id"' in res else "FAIL"), os.path.join(rel, name), "" if '"id"' in res else res[:120]); n += 1
    print(f"{n} files processed")


if __name__ == "__main__":
    if "--regenerate" in sys.argv or not os.path.isdir(ROOT):  # generating is slow (audio/video); files are kept
        build()
        all_formats()
        print("Created sample files in", ROOT)
    if "--upload" in sys.argv:
        upload()
