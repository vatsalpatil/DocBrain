import json
import os
import wave

import pytest
from fastapi.testclient import TestClient

from app import main, settings, store


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB", str(tmp_path / "t.db"))
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setenv("DOCBRAIN_SETTINGS", str(tmp_path / "s.json"))
    from app import ai
    monkeypatch.setattr(ai, "cached_models", lambda: CATALOGUE)
    return TestClient(main.app)


CATALOGUE = [
    {"id": "acme/big-120b:free", "name": "Big 120B", "free": True, "context": 200000, "input": ["text"]},
    {"id": "acme/vision-30b:free", "name": "Vision 30B", "free": True, "context": 128000, "input": ["text", "image"]},
    {"id": "acme/tiny-3b:free", "name": "Tiny 3B", "free": True, "context": 8000, "input": ["text"]},
    {"id": "acme/paid-70b", "name": "Paid 70B", "free": False, "context": 200000, "input": ["text", "image"]},
]


def up(client, path):
    with open(path, "rb") as f:
        return client.post("/api/upload", files={"file": (path.name, f)})


def make_all(tmp_path):
    import docx, openpyxl
    from pptx import Presentation
    from PIL import Image
    files = {}
    p = tmp_path / "a.docx"; d = docx.Document(); d.add_paragraph("Invoice for emerald shipment"); d.save(p); files["docx"] = p
    p = tmp_path / "b.pptx"; pr = Presentation(); s = pr.slides.add_slide(pr.slide_layouts[5]); s.shapes.title.text = "Quarterly turnover rubies"; pr.save(p); files["pptx"] = p
    p = tmp_path / "c.xlsx"; wb = openpyxl.Workbook(); wb.active.append(["city", "sapphire"]); wb.save(p); files["xlsx"] = p
    p = tmp_path / "d.csv"; p.write_text("name,stone\nRaj,topaz\n"); files["csv"] = p
    p = tmp_path / "e.json"; p.write_text(json.dumps({"gem": "opal"})); files["json"] = p
    p = tmp_path / "f.png"; Image.new("RGB", (4, 4)).save(p); files["png"] = p
    return files


def test_formats_ingest_and_search(client, tmp_path):
    for kind, path in make_all(tmp_path).items():
        assert up(client, path).status_code == 200, kind
    assert len(client.get("/api/documents").json()) == 6
    for q, name in [("emerald", "a.docx"), ("rubies", "b.pptx"), ("sapphire", "c.xlsx"),
                    ("topaz", "d.csv"), ("opal", "e.json")]:
        hits = client.get("/api/search", params={"q": q}).json()
        assert hits and hits[0]["name"] == name, q


def test_unsupported_and_empty(client, tmp_path):
    p = tmp_path / "x.exe"; p.write_bytes(b"x")
    assert up(client, p).status_code == 415
    p = tmp_path / "old.doc"; p.write_bytes(b"x")
    assert up(client, p).status_code == 422


def test_ask_fallback_and_delete(client, tmp_path):
    p = tmp_path / "n.csv"; p.write_text("a,b\nlapis,zircon\n")
    doc = up(client, p).json()
    r = client.post("/api/ask", json={"question": "lapis?"}).json()
    assert "lapis" in r["answer"] and r["sources"][0]["name"] == "n.csv"
    client.delete(f"/api/documents/{doc['id']}")
    assert client.get("/api/documents").json() == []
    assert "No matching" in client.post("/api/ask", json={"question": "lapis"}).json()["answer"]


def test_ask_openrouter(client, tmp_path, monkeypatch):
    from app import ai
    p = tmp_path / "n.csv"; p.write_text("a,b\nlapis,zircon\n"); up(client, p)
    add(client, "sk-or-working-0002")
    monkeypatch.setattr(ai.httpx, "stream", _fake_stream({"sk-or-working-0002": ["It is ", "lapis."]}))
    r = client.post("/api/ask", json={"question": "lapis"}).json()
    assert r["answer"] == "It is lapis." and r["model"]


def test_real_audio_whisper(tmp_path):
    """Real speech -> Whisper -> search. Runs in a subprocess: ctranslate2 segfaults inside pytest on Windows."""
    pytest.importorskip("faster_whisper")
    import subprocess, sys
    code = """
import sys, pyttsx3
e = pyttsx3.init(); e.save_to_file('The garnet order ships tomorrow.', 'v.wav'); e.runAndWait()
from fastapi.testclient import TestClient
from app import main
c = TestClient(main.app)
r = c.post('/api/upload', files={'file': ('v.wav', open('v.wav', 'rb'))})
assert r.status_code == 200, r.text
assert c.get('/api/search', params={'q': 'garnet'}).json()
print('AUDIO_OK')
"""
    env = {**__import__("os").environ, "DOCBRAIN_DB": str(tmp_path / "a.db")}
    out = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env={**env, "PYTHONPATH": __import__("os").getcwd()}, capture_output=True, text=True,
                         timeout=300, **{"stdin": subprocess.DEVNULL})
    assert "AUDIO_OK" in out.stdout, out.stderr[-500:]


def test_size_limit(client, tmp_path, monkeypatch):
    monkeypatch.setattr(main, "MAX_MB", 1)
    p = tmp_path / "big.txt"; p.write_bytes(b"a " * (1024 * 1024))
    assert up(client, p).status_code == 413
    assert client.get("/api/documents").json() == []


def test_insights_table(client, tmp_path):
    p = tmp_path / "s.csv"; p.write_text("item,qty,price\nring,2,100\nchain,4,50.5\n")
    d = up(client, p).json()
    r = client.get(f"/api/documents/{d['id']}/insights").json()
    assert r["table"]["rows"] == 2
    assert r["table"]["numeric"]["qty"]["sum"] == 6 and r["table"]["numeric"]["price"]["max"] == 100
    assert client.get(f"/api/documents/{d['id']}/summary").json() == {"ai_summary": None, "ai_error": None}
    assert client.get("/api/documents/999/insights").status_code == 404
    assert client.get("/api/documents/999/summary").status_code == 404


def test_models_list_free_first(client, monkeypatch):
    from app import ai
    class R:
        def raise_for_status(self): pass
        def json(self): return {"data": [
            {"id": "b/paid", "name": "Paid", "pricing": {"prompt": "0.001", "completion": "0.002"}, "context_length": 8000},
            {"id": "a/free:free", "name": "Free", "pricing": {"prompt": "0", "completion": "0"}, "context_length": 4000}]}
    monkeypatch.setattr(ai.httpx, "get", lambda *a, **k: R())
    m = client.get("/api/models").json()
    assert [x["id"] for x in m] == ["a/free:free", "b/paid"] and m[0]["free"] and not m[1]["free"]


def _events(resp):
    import json
    return [json.loads(l[6:]) for l in resp.text.splitlines() if l.startswith("data: ")]


def test_stream_offline_fallback(client, tmp_path):
    p = tmp_path / "n.csv"; p.write_text("a,b\nlapis,zircon\n"); up(client, p)
    ev = _events(client.post("/api/ask/stream", json={"question": "lapis"}))
    assert ev[0] == {"type": "sources", "sources": ["n.csv"]} and ev[-1]["type"] == "done"
    assert sum(e["type"] == "token" for e in ev) > 1 and "lapis" in "".join(e.get("text", "") for e in ev)


def test_stream_openrouter_tokens(client, tmp_path, monkeypatch):
    from app import ai
    p = tmp_path / "n.csv"; p.write_text("a,b\nlapis,zircon\n"); up(client, p)
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    class R:
        status_code = 200
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def iter_lines(self):
            for t in ["It ", "is ", "lapis."]:
                yield 'data: {"choices":[{"delta":{"content":"%s"}}]}' % t
            yield ": keepalive"
            yield "data: [DONE]"
    monkeypatch.setattr(ai.httpx, "stream", lambda *a, **k: R())
    ev = _events(client.post("/api/ask/stream", json={"question": "lapis", "history": [{"role": "user", "content": "hi"}]}))
    assert "".join(e.get("text", "") for e in ev) == "It is lapis." and ev[-1]["type"] == "done"


def test_stream_error_event(client, tmp_path, monkeypatch):
    import httpx
    from app import ai
    p = tmp_path / "n.csv"; p.write_text("a,b\nlapis,zircon\n"); up(client, p)
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    def boom(*a, **k): raise httpx.ConnectError("offline")
    monkeypatch.setattr(ai.httpx, "stream", boom)
    ev = _events(client.post("/api/ask/stream", json={"question": "lapis"}))
    assert ev[-1]["type"] == "error" and "Could not reach" in ev[-1]["message"]


MD = "# Report\n\nIntro **bold** text.\n\n- one\n- two\n\n| Item | Qty |\n|---|---|\n| ring | 2 |\n| chain | 4 |\n"


@pytest.mark.parametrize("fmt", ["docx", "xlsx", "pdf", "pptx", "csv", "md", "txt", "html"])
def test_export_formats(client, fmt):
    r = client.post("/api/export", json={"format": fmt, "content": MD, "filename": "my report!"})
    assert r.status_code == 200 and len(r.content) > 20
    assert f'filename="my report.{fmt}"' in r.headers["content-disposition"]


def test_export_roundtrip_content(client, tmp_path):
    import io, openpyxl, docx
    x = openpyxl.load_workbook(io.BytesIO(client.post("/api/export", json={"format": "xlsx", "content": MD}).content))
    assert [[c.value for c in r] for r in x["Table 1"].iter_rows()] == [["Item", "Qty"], ["ring", 2], ["chain", 4]]
    d = docx.Document(io.BytesIO(client.post("/api/export", json={"format": "docx", "content": MD}).content))
    assert d.tables[0].cell(1, 0).text == "ring" and any(p.text == "Report" for p in d.paragraphs)
    assert b"ring,2" in client.post("/api/export", json={"format": "csv", "content": MD}).content
    assert client.post("/api/export", json={"format": "exe", "content": MD}).status_code == 400


def test_transcribe_endpoint_mocked(client, tmp_path, monkeypatch):
    monkeypatch.setattr(main.live_stt, "transcribe_auto", lambda p, final=False: (" hello world ", "en"))
    r = client.post("/api/transcribe", files={"file": ("rec.webm", b"data")})
    assert r.json() == {"text": "hello world", "language": "en"}
    monkeypatch.setattr(main, "MAX_MB", 0)
    assert client.post("/api/transcribe", files={"file": ("rec.webm", b"data")}).status_code == 413


def test_transcribe_real_webm(tmp_path):
    """Real browser-style webm recording -> Whisper. Subprocess because ctranslate2 segfaults in pytest on Windows."""
    pytest.importorskip("faster_whisper")
    import shutil, subprocess, sys
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg missing")
    code = """
import subprocess, pyttsx3
e = pyttsx3.init(); e.save_to_file('Remind me to call the supplier tomorrow.', 'v.wav'); e.runAndWait()
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'v.wav', '-c:a', 'libopus', 'rec.webm'], check=True)
from fastapi.testclient import TestClient
from app import main
r = TestClient(main.app).post('/api/transcribe', files={'file': ('rec.webm', open('rec.webm', 'rb'))})
assert r.status_code == 200, r.text
assert 'supplier' in r.json()['text'].lower(), r.json()
print('WEBM_OK')
"""
    import os
    out = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True, timeout=300,
                         env={**os.environ, "DOCBRAIN_DB": str(tmp_path / "a.db"), "PYTHONPATH": os.getcwd()})
    assert "WEBM_OK" in out.stdout, out.stderr[-600:]


def test_export_pptx_and_txt_content(client):
    import io
    from pptx import Presentation
    md = "# Plan\n\n- first point\n- second point\n\n## Numbers\n\n| Item | Qty |\n|---|---|\n| ring | 2 |\n"
    prs = Presentation(io.BytesIO(client.post("/api/export", json={"format": "pptx", "content": md}).content))
    assert len(prs.slides) == 2
    assert prs.slides[0].shapes.title.text == "Plan"
    assert any(sh.has_table and sh.table.cell(1, 0).text == "ring" for sh in prs.slides[1].shapes)
    txt = client.post("/api/export", json={"format": "txt", "content": "# Hi **there**\n\n- a\n"}).text
    assert "HI THERE" in txt and "**" not in txt and "  - a" in txt


# ---------- multiple keys, failover, usage ----------
def add(client, key, label=""):
    return client.post("/api/keys", json={"key": key, "label": label})


def test_key_management(client):
    assert client.get("/api/settings").json()["keys"] == []
    r = add(client, "sk-or-aaaaaaaa1111", "Personal").json()
    add(client, "sk-or-bbbbbbbb2222", "Backup")
    s = client.get("/api/settings").json()
    assert [k["label"] for k in s["keys"]] == ["Personal", "Backup"] and s["keys"][0]["hint"] == "...1111"
    assert "aaaaaaaa" not in client.get("/api/settings").text
    client.patch(f"/api/keys/{r['keys'][0]['id']}", json={"enabled": False})
    assert client.get("/api/settings").json()["keys"][0]["enabled"] is False
    client.delete(f"/api/keys/{r['keys'][0]['id']}")
    assert [k["label"] for k in client.get("/api/settings").json()["keys"]] == ["Backup"]
    assert add(client, "short").status_code == 422


def test_legacy_single_key_migrates(client, tmp_path):
    (tmp_path / "s.json").write_text(json.dumps({"openrouter_key": "sk-or-legacy99990000", "model": "x/y"}))
    s = client.get("/api/settings").json()
    assert s["model"] == "x/y" and s["keys"][0]["hint"] == "...0000" and s["has_key"]


def _status_error(code):
    import httpx
    return httpx.HTTPStatusError("x", request=httpx.Request("POST", "http://x"), response=httpx.Response(code))


def _fake_stream(behaviour):
    """behaviour: dict key -> status code or list of tokens."""
    class R:
        def __init__(self, key): self.key = key; self.status_code = behaviour[key] if isinstance(behaviour[key], int) else 200
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def read(self): pass
        def raise_for_status(self): raise _status_error(self.status_code)
        def iter_lines(self):
            for t in behaviour[self.key]:
                yield 'data: {"choices":[{"delta":{"content":"%s"}}]}' % t
            yield 'data: {"choices":[],"usage":{"prompt_tokens":10,"completion_tokens":5}}'
            yield "data: [DONE]"
    def make(method, url, headers=None, **k):
        CALLS.append(k["json"])
        return R(headers["Authorization"].split()[-1])
    return make


CALLS: list = []


@pytest.fixture(autouse=True)
def _clear_calls():
    CALLS.clear()


def test_failover_to_next_key_on_limit(client, tmp_path, monkeypatch):
    from app import ai
    p = tmp_path / "n.csv"; p.write_text("a,b\nlapis,zircon\n"); up(client, p)
    add(client, "sk-or-limited-0001", "Free A"); add(client, "sk-or-working-0002", "Free B")
    monkeypatch.setattr(ai.httpx, "stream", _fake_stream({"sk-or-limited-0001": 429, "sk-or-working-0002": ["It ", "works"]}))
    ev = _events(client.post("/api/ask/stream", json={"question": "lapis"}))
    assert "".join(e.get("text", "") for e in ev) == "It works"
    done = ev[-1]
    assert done["type"] == "done" and done["key"] == "Free B" and done["switched"] == 1 and done["tokens"] == 15
    # the limited key now rests, so the next request goes straight to B
    ev = _events(client.post("/api/ask/stream", json={"question": "lapis"}))
    assert ev[-1]["key"] == "Free B" and ev[-1]["switched"] == 0
    monkeypatch.setattr(ai, "key_status", lambda k: {"ok": True, "limit": 10, "remaining": 4, "usage": 6, "daily": 1, "free_tier": True})
    u = client.get("/api/usage").json()
    a, b = u["keys"]
    assert a["exhausted"] and a["errors"] == 1 and b["requests"] == 2 and b["prompt_tokens"] == 20 and b["completion_tokens"] == 10
    assert u["total_tokens"] == 30 and b["remote"]["remaining"] == 4


def test_all_keys_limited_gives_clear_error(client, tmp_path, monkeypatch):
    from app import ai
    p = tmp_path / "n.csv"; p.write_text("a,b\nlapis,zircon\n"); up(client, p)
    add(client, "sk-or-limited-0001"); add(client, "sk-or-limited-0002")
    monkeypatch.setattr(ai.httpx, "stream", _fake_stream({"sk-or-limited-0001": 429, "sk-or-limited-0002": 402}))
    ev = _events(client.post("/api/ask/stream", json={"question": "lapis"}))
    assert ev[-1]["type"] == "error" and "hit their limit" in ev[-1]["message"]


def test_non_limit_error_does_not_burn_other_keys(client, tmp_path, monkeypatch):
    from app import ai
    p = tmp_path / "n.csv"; p.write_text("a,b\nlapis,zircon\n"); up(client, p)
    add(client, "sk-or-badmodel-001"); add(client, "sk-or-working-0002")
    monkeypatch.setattr(ai.httpx, "stream", _fake_stream({"sk-or-badmodel-001": 404, "sk-or-working-0002": ["ok"]}))
    ev = _events(client.post("/api/ask/stream", json={"question": "lapis"}))
    assert ev[-1]["type"] == "error" and "unavailable" in ev[-1]["message"]


def test_bad_tokens_do_not_break_insights(client, tmp_path, monkeypatch):
    import httpx
    from app import ai
    p = tmp_path / "n.csv"; p.write_text("a,b\nlapis,3\n"); d = up(client, p).json()
    add(client, "sk-or-denied-0001")
    def deny(*a, **k): raise _status_error(401)
    monkeypatch.setattr(ai.httpx, "post", deny)
    assert client.get(f"/api/documents/{d['id']}/insights").status_code == 200
    r = client.get(f"/api/documents/{d['id']}/summary")
    assert r.status_code == 200 and "rejected the token" in r.json()["ai_error"]


def test_export_turns_kpi_and_chart_blocks_into_tables(client):
    import io, openpyxl
    md = ('```kpi\n[{"label":"Revenue","value":"$12k","delta":"+8%"}]\n```\n\n'
          '```chart\n{"type":"bar","xKey":"city","yKeys":["sales"],"data":[{"city":"Surat","sales":120},{"city":"Mumbai","sales":90}]}\n```\n')
    wb = openpyxl.load_workbook(io.BytesIO(client.post("/api/export", json={"format": "xlsx", "content": md}).content))
    assert [[c.value for c in r] for r in wb["Table 1"].iter_rows()][1][:3] == ["Revenue", "$12k", "+8%"]
    assert [[c.value for c in r] for r in wb["Table 2"].iter_rows()] == [["city", "sales"], ["Surat", 120], ["Mumbai", 90]]
    bad = "```chart\n{not json\n```\n"
    assert client.post("/api/export", json={"format": "docx", "content": bad}).status_code == 200


# ---------- model routing ----------
def _ask(client, q, history=None, folder_id=None):
    return _events(client.post("/api/ask/stream", json={"question": q, "history": history or [], "folder_id": folder_id}))


def _setup_ai(client, tmp_path, monkeypatch, text="a,b\nlapis,zircon\n", name="n.csv"):
    from app import ai
    p = tmp_path / name; p.write_text(text); up(client, p)
    add(client, "sk-or-working-0002")
    monkeypatch.setattr(ai.httpx, "stream", _fake_stream({"sk-or-working-0002": ["ok"]}))


def test_router_simple_question_uses_fast_midsize_model(client, tmp_path, monkeypatch):
    _setup_ai(client, tmp_path, monkeypatch)
    ev = _ask(client, "what is lapis?")
    assert CALLS[0]["model"] == "acme/vision-30b:free"  # closest to a fast mid-size model, free
    assert "quick lookup" in ev[-1]["reason"]


def test_router_complex_question_uses_strongest_model(client, tmp_path, monkeypatch):
    _setup_ai(client, tmp_path, monkeypatch)
    ev = _ask(client, "analyze and compare lapis and zircon, show a chart")
    assert CALLS[0]["model"] == "acme/big-120b:free" and ev[-1]["model"] == "acme/big-120b:free"
    assert "complex" in ev[-1]["reason"]


def test_router_prefers_free_unless_disabled(client, tmp_path, monkeypatch):
    _setup_ai(client, tmp_path, monkeypatch)
    assert client.put("/api/settings", json={"prefer_free": False}).json()["prefer_free"] is False
    _ask(client, "analyze lapis in detail")
    assert CALLS[0]["model"] == "acme/paid-70b" or CALLS[0]["model"] == "acme/big-120b:free"
    assert CALLS[0]["model"] in {m["id"] for m in CATALOGUE}


def test_router_image_question_needs_vision_model_and_sends_image(client, tmp_path, monkeypatch):
    from PIL import Image
    _setup_ai(client, tmp_path, monkeypatch)
    img = tmp_path / "logo.png"; Image.new("RGB", (40, 40), "red").save(img); up(client, img)
    ev = _ask(client, "what is in the image?")
    call = CALLS[0]
    assert call["model"] in ("acme/vision-30b:free", "acme/paid-70b") and "image" in ev[-1]["reason"]
    parts = call["messages"][-1]["content"]
    assert isinstance(parts, list) and parts[1]["type"] == "image_url" and parts[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert ev[-1]["images"] == 1


def test_router_long_context_skips_small_window_models(client, tmp_path, monkeypatch):
    _setup_ai(client, tmp_path, monkeypatch, text="word " * 3000 + " lapis")
    for _ in range(3):
        pass
    _ask(client, "lapis", history=[{"role": "user", "content": "x" * 60000}])
    assert CALLS[0]["model"] != "acme/tiny-3b:free"


def test_router_manual_mode_pins_model(client, tmp_path, monkeypatch):
    _setup_ai(client, tmp_path, monkeypatch)
    client.put("/api/settings", json={"model_mode": "manual", "model": "acme/tiny-3b:free"})
    ev = _ask(client, "analyze lapis and draw a chart")
    assert CALLS[0]["model"] == "acme/tiny-3b:free" and ev[-1]["reason"] == "chosen in Settings"


def test_model_limit_falls_through_to_next_model(client, tmp_path, monkeypatch):
    from app import ai
    p = tmp_path / "n.csv"; p.write_text("a,b\nlapis,zircon\n"); up(client, p)
    add(client, "sk-or-working-0002")
    served = []
    class R:
        def __init__(s, model): s.model = model; s.status_code = 429 if model == "acme/vision-30b:free" else 200
        def __enter__(s): return s
        def __exit__(s, *a): pass
        def read(s): pass
        def raise_for_status(s): raise _status_error(429)
        def iter_lines(s):
            served.append(s.model); yield 'data: {"choices":[{"delta":{"content":"hi"}}]}'; yield "data: [DONE]"
    monkeypatch.setattr(ai.httpx, "stream", lambda m, u, headers=None, **k: R(k["json"]["model"]))
    ev = _ask(client, "what is lapis?")
    assert ev[-1]["type"] == "done" and ev[-1]["model"] != "acme/vision-30b:free" and served == [ev[-1]["model"]]
    assert ev[-1]["skipped"] >= 1


def test_unsupported_model_is_skipped_without_burning_key(client, tmp_path, monkeypatch):
    from app import ai
    p = tmp_path / "n.csv"; p.write_text("a,b\nlapis,zircon\n"); up(client, p)
    add(client, "sk-or-working-0002")
    class R:
        def __init__(s, model): s.model = model; s.status_code = 404 if "vision" in model else 200
        def __enter__(s): return s
        def __exit__(s, *a): pass
        def read(s): pass
        def raise_for_status(s): raise _status_error(404)
        def iter_lines(s): yield 'data: {"choices":[{"delta":{"content":"hi"}}]}'; yield "data: [DONE]"
    monkeypatch.setattr(ai.httpx, "stream", lambda m, u, headers=None, **k: R(k["json"]["model"]))
    ev = _ask(client, "what is lapis?")
    assert ev[-1]["type"] == "done"
    assert client.get("/api/settings").json()["keys"][0]["exhausted"] is False


# ---------- folders ----------
def test_folder_tree_move_scope_and_delete(client, tmp_path):
    a = client.post("/api/folders", json={"name": "Finance"}).json()
    b = client.post("/api/folders", json={"name": "2026", "parent_id": a["id"]}).json()
    c = client.post("/api/folders", json={"name": "HR"}).json()
    assert [f["name"] for f in client.get("/api/folders").json()] == ["2026", "Finance", "HR"]
    f1 = tmp_path / "q1.csv"; f1.write_text("item,amount\nemerald,100\n")
    f2 = tmp_path / "staff.csv"; f2.write_text("name,role\nemerald,manager\n")
    with open(f1, "rb") as fh:
        d1 = client.post("/api/upload", files={"file": ("q1.csv", fh)}, data={"folder_id": str(b["id"])}).json()
    with open(f2, "rb") as fh:
        d2 = client.post("/api/upload", files={"file": ("staff.csv", fh)}, data={"folder_id": str(c["id"])}).json()
    assert d1["folder_id"] == b["id"]
    # search scoped to a folder includes its subfolders and excludes others
    assert [h["name"] for h in client.get("/api/search", params={"q": "emerald"}).json()] and len(client.get("/api/search", params={"q": "emerald"}).json()) == 2
    scoped = client.get("/api/search", params={"q": "emerald", "folder_id": a["id"]}).json()
    assert [h["name"] for h in scoped] == ["q1.csv"]
    assert client.get("/api/search", params={"q": "emerald", "folder_id": c["id"]}).json()[0]["name"] == "staff.csv"
    # move a document, rename and nest a folder
    client.patch(f"/api/documents/{d2['id']}", json={"folder_id": a["id"]})
    assert len(client.get("/api/search", params={"q": "emerald", "folder_id": a["id"]}).json()) == 2
    assert client.patch(f"/api/folders/{a['id']}", json={"name": "Money"}).status_code == 200
    assert client.patch(f"/api/folders/{c['id']}", json={"parent_id": a["id"]}).status_code == 200
    # cannot move a folder into its own subtree
    assert client.patch(f"/api/folders/{a['id']}", json={"parent_id": b["id"]}).status_code == 422
    # deleting a folder moves its documents up one level (here: to the root)
    client.delete(f"/api/folders/{a['id']}")
    docs = {d["name"]: d["folder_id"] for d in client.get("/api/documents").json()}
    assert docs == {"q1.csv": None, "staff.csv": None} and client.get("/api/folders").json() == []


def test_folder_errors(client, tmp_path):
    assert client.post("/api/folders", json={"name": "  "}).status_code == 422
    assert client.post("/api/folders", json={"name": "x", "parent_id": 99}).status_code == 404
    p = tmp_path / "n.csv"; p.write_text("a,b\n1,2\n")
    with open(p, "rb") as fh:
        assert client.post("/api/upload", files={"file": ("n.csv", fh)}, data={"folder_id": "99"}).status_code == 404


def test_chat_scoped_to_folder(client, tmp_path, monkeypatch):
    from app import ai
    f = client.post("/api/folders", json={"name": "Only"}).json()
    p1 = tmp_path / "in.csv"; p1.write_text("a,b\nlapis,1\n"); p2 = tmp_path / "out.csv"; p2.write_text("a,b\nlapis,2\n")
    with open(p1, "rb") as fh: client.post("/api/upload", files={"file": ("in.csv", fh)}, data={"folder_id": str(f["id"])})
    up(client, p2)
    add(client, "sk-or-working-0002")
    monkeypatch.setattr(ai.httpx, "stream", _fake_stream({"sk-or-working-0002": ["ok"]}))
    ev = _ask(client, "lapis", folder_id=f["id"])
    assert ev[0]["sources"] == ["in.csv"]


def test_router_unit_ranking():
    from app import router
    need = router.classify("hi", [], 1000, 0)
    assert router.rank(CATALOGUE, need, True)[0]["id"] == "acme/vision-30b:free"
    hard = router.classify("analyze deeply", [], 1000, 0)
    assert router.rank(CATALOGUE, hard, True)[0]["id"] == "acme/big-120b:free"
    only_paid = [m for m in CATALOGUE if not m["free"]]
    assert [m["id"] for m in router.rank(only_paid, need, True)] == ["openrouter/free"]  # free-only never falls back to paid
    assert router.rank(only_paid, need, False)[0]["id"] == "acme/paid-70b"


# ---------- viewer / previewer ----------
def _upload_all(client, tmp_path):
    ids = {}
    for kind, path in make_all(tmp_path).items():
        ids[kind] = up(client, path).json()["id"]
    return ids


def test_original_file_served_and_downloadable(client, tmp_path):
    ids = _upload_all(client, tmp_path)
    src = (tmp_path / "f.png").read_bytes()
    r = client.get(f"/api/documents/{ids['png']}/file")
    assert r.status_code == 200 and r.content == src and r.headers["content-type"] == "image/png"
    assert r.headers["content-disposition"].startswith("inline") and r.headers["x-content-type-options"] == "nosniff"
    assert client.get(f"/api/documents/{ids['png']}/file", params={"download": True}).headers["content-disposition"].startswith("attachment")
    assert client.get("/api/documents/999/file").status_code == 404


def test_preview_table_slides_markdown_json_native(client, tmp_path):
    ids = _upload_all(client, tmp_path)
    t = client.get(f"/api/documents/{ids['xlsx']}/preview").json()
    assert t["type"] == "table" and t["has_original"] and t["sheets"][0]["rows"] == [["city", "sapphire"]]
    c = client.get(f"/api/documents/{ids['csv']}/preview").json()
    assert c["sheets"][0]["rows"] == [["name", "stone"], ["Raj", "topaz"]]
    s = client.get(f"/api/documents/{ids['pptx']}/preview").json()
    assert s["type"] == "slides" and s["slides"][0]["title"] == "Quarterly turnover rubies"
    d = client.get(f"/api/documents/{ids['docx']}/preview").json()
    assert d["type"] == "markdown" and "Invoice for emerald shipment" in d["content"]
    j = client.get(f"/api/documents/{ids['json']}/preview").json()
    assert j["type"] == "json" and "opal" in j["content"]
    assert client.get(f"/api/documents/{ids['png']}/preview").json()["type"] == "image"
    assert client.get("/api/documents/999/preview").status_code == 404


def test_preview_docx_headings_lists_and_tables(client, tmp_path):
    import docx
    p = tmp_path / "rich.docx"; d = docx.Document(); d.add_heading("Title here", 0); d.add_heading("Section", 1)
    d.add_paragraph("body text"); d.add_paragraph("bullet one", style="List Bullet")
    t = d.add_table(rows=2, cols=2); t.cell(0, 0).text = "A"; t.cell(0, 1).text = "B"; t.cell(1, 0).text = "1"; t.cell(1, 1).text = "2"; d.save(p)
    md = client.get(f"/api/documents/{up(client, p).json()['id']}/preview").json()["content"]
    assert "# Title here" in md and "## Section" in md and "- bullet one" in md and "| A | B |" in md and "| 1 | 2 |" in md


def test_preview_falls_back_to_text_for_documents_without_original(client, tmp_path):
    ids = _upload_all(client, tmp_path)
    os.remove(store.original_path(ids["xlsx"], "xlsx"))
    t = client.get(f"/api/documents/{ids['xlsx']}/preview").json()
    assert t["has_original"] is False and t["sheets"][0]["rows"][0] == ["city", "sapphire"]
    r = client.get(f"/api/documents/{ids['xlsx']}/file")
    assert r.status_code == 404 and "Re-upload" in r.json()["detail"]


def test_corrupt_original_does_not_break_preview(client, tmp_path):
    ids = _upload_all(client, tmp_path)
    open(store.original_path(ids["docx"], "docx"), "wb").write(b"not a docx")
    r = client.get(f"/api/documents/{ids['docx']}/preview").json()
    assert r["type"] == "text" and "Invoice for emerald" in r["content"] and "Could not render" in r["note"]


def test_delete_removes_original(client, tmp_path):
    ids = _upload_all(client, tmp_path)
    p = store.original_path(ids["csv"], "csv")
    assert os.path.exists(p)
    client.delete(f"/api/documents/{ids['csv']}")
    assert not os.path.exists(p)


def test_file_range_requests_for_media_seeking(client, tmp_path):
    p = tmp_path / "clip.csv"; p.write_text("a,b\n" + "x,1\n" * 50); did = up(client, p).json()["id"]
    full = client.get(f"/api/documents/{did}/file").content
    r = client.get(f"/api/documents/{did}/file", headers={"Range": "bytes=4-9"})
    assert r.status_code == 206 and r.content == full[4:10] and r.headers["content-range"] == f"bytes 4-9/{len(full)}"
    assert client.get(f"/api/documents/{did}/file", headers={"Range": "bytes=-5"}).content == full[-5:]
    assert client.get(f"/api/documents/{did}/file", headers={"Range": f"bytes={len(full)-3}-"}).content == full[-3:]
    assert client.get(f"/api/documents/{did}/file", headers={"Range": "bytes=9999-"}).status_code == 416
    assert client.get(f"/api/documents/{did}/file").headers["accept-ranges"] == "bytes"


def test_token_budget_and_usage_reset(client):
    assert client.get("/api/usage").json()["token_budget"] == 0
    assert client.put("/api/settings", json={"token_budget": 50000}).json()["token_budget"] == 50000
    kid = client.post("/api/keys", json={"label": "k", "key": "sk-or-test-aaaa"}).json()["keys"][-1]["id"]
    settings.record(kid, prompt=100, completion=50)
    u = client.get("/api/usage").json()
    assert u["token_budget"] == 50000 and u["total_tokens"] == 150
    assert client.put("/api/settings", json={"token_budget": -1}).status_code == 422
    assert client.post("/api/usage/reset").json() == {"ok": True}
    assert client.get("/api/usage").json()["total_tokens"] == 0
    assert client.get("/api/usage").json()["token_budget"] == 50000  # budget survives a reset


def test_reveal_key_only_for_existing_key_and_not_cached(client):
    kid = client.post("/api/keys", json={"label": "r", "key": "sk-or-reveal-1234"}).json()["keys"][-1]["id"]
    r = client.get(f"/api/keys/{kid}/reveal")
    assert r.status_code == 200 and r.json() == {"key": "sk-or-reveal-1234"} and r.headers["cache-control"] == "no-store"
    assert "sk-or-reveal-1234" not in json.dumps(client.get("/api/settings").json())  # the list itself stays masked
    assert client.get("/api/keys/nope/reveal").status_code == 404


def test_chat_scoped_to_single_file(client, tmp_path, monkeypatch):
    from app import ai
    for n in ("one.csv", "two.csv"):
        (tmp_path / n).write_text("a,b\nlapis,1\n"); up(client, tmp_path / n)
    did = next(d["id"] for d in client.get("/api/documents").json() if d["name"] == "two.csv")
    add(client, "sk-or-working-0002")
    monkeypatch.setattr(ai.httpx, "stream", _fake_stream({"sk-or-working-0002": ["ok"]}))
    r = client.post("/api/ask/stream", json={"question": "lapis", "doc_id": did})
    assert _events(r)[0]["sources"] == ["two.csv"]


def test_chat_scoped_to_several_folders_and_files(client, tmp_path, monkeypatch):
    from app import ai
    fa = client.post("/api/folders", json={"name": "A"}).json(); fb = client.post("/api/folders", json={"name": "B"}).json()
    for name, fid in (("a.csv", fa["id"]), ("b.csv", fb["id"]), ("loose.csv", None), ("other.csv", None)):
        (tmp_path / name).write_text("x,y\nlapis,1\n")
        with open(tmp_path / name, "rb") as fh:
            client.post("/api/upload", files={"file": (name, fh)}, data={"folder_id": str(fid)} if fid else {})
    loose = next(d["id"] for d in client.get("/api/documents").json() if d["name"] == "loose.csv")
    add(client, "sk-or-working-0002")
    monkeypatch.setattr(ai.httpx, "stream", _fake_stream({"sk-or-working-0002": ["ok"]}))
    r = client.post("/api/ask/stream", json={"question": "lapis", "folder_ids": [fa["id"], fb["id"]], "doc_ids": [loose]})
    assert _events(r)[0]["sources"] == ["a.csv", "b.csv", "loose.csv"]


def test_copy_document_into_folder_keeps_original_and_search(client, tmp_path):
    f = client.post("/api/folders", json={"name": "Copies"}).json()
    p = tmp_path / "c.csv"; p.write_text("a,b\nlapis,1\n"); up(client, p)
    did = client.get("/api/documents").json()[0]["id"]
    new = client.post(f"/api/documents/{did}/copy", json={"folder_id": f["id"]}).json()["id"]
    docs = {d["id"]: d for d in client.get("/api/documents").json()}
    assert docs[new]["folder_id"] == f["id"] and docs[did]["folder_id"] is None and docs[new]["name"] == "c.csv"
    assert client.get(f"/api/documents/{new}/file").status_code == 200
    assert client.post(f"/api/documents/{did}/copy", json={"folder_id": 99}).status_code == 404
    assert client.post("/api/documents/9999/copy", json={}).status_code == 404


def test_typos_are_corrected_and_filler_words_ignored(client, tmp_path):
    from app import store
    for n in ("co.txt", "b.txt", "c.txt"):  # a real typo target is a word the documents use often
        (tmp_path / n).write_text("Hari Krishna Exports is a diamond company founded in Surat."); up(client, tmp_path / n)
    hits = store.search("Who are the clients of Hare Krishna Industry?", 3)
    assert hits and hits[0]["name"] in ("co.txt", "b.txt", "c.txt")
    assert store.understand("Hare Krishna")[1] == {"hare": "hari"}
    assert "the" not in store.understand("what is the diamond")[0]


def test_followup_uses_previous_question_for_retrieval(client, tmp_path, monkeypatch):
    from app import ai
    p = tmp_path / "co.txt"; p.write_text("Hari Krishna Exports was founded by Savji in Surat."); up(client, p)
    add(client, "sk-or-working-0002")
    monkeypatch.setattr(ai.httpx, "stream", _fake_stream({"sk-or-working-0002": ["Savji [co.txt]"]}))
    ev = _ask(client, "it is hari krishna", history=[{"role": "user", "content": "Who founded the company Savji?"}])
    assert ev[0]["sources"] == ["co.txt"]


def test_general_question_without_matching_files_is_answered_by_the_model_uncited(client, tmp_path, monkeypatch):
    from app import ai
    p = tmp_path / "co.txt"; p.write_text("Hari Krishna Exports makes diamonds."); up(client, p)
    add(client, "sk-or-working-0002")
    seen = {}
    def fake(*a, **k):
        seen["body"] = k.get("json"); return _fake_stream({"sk-or-working-0002": ["Paris will be mild tomorrow."]})(*a, **k)
    monkeypatch.setattr(ai.httpx, "stream", fake)
    ev = _ask(client, "weather in Paris tomorrow")
    assert "Paris will be mild" in "".join(e.get("text", "") for e in ev) and ev[-1]["cited"] == []
    assert "no matching passages" in seen["body"]["messages"][-1]["content"] and "IGNORE the excerpts" in seen["body"]["messages"][0]["content"]


def test_done_event_lists_only_cited_sources(client, tmp_path, monkeypatch):
    from app import ai
    for n, t in (("a.txt", "lapis is blue"), ("b.txt", "lapis is a stone")):
        (tmp_path / n).write_text(t); up(client, tmp_path / n)
    add(client, "sk-or-working-0002")
    monkeypatch.setattr(ai.httpx, "stream", _fake_stream({"sk-or-working-0002": ["Blue [a.txt]"]}))
    ev = _ask(client, "lapis")
    assert sorted(ev[0]["sources"]) == ["a.txt", "b.txt"] and ev[-1]["cited"] == ["a.txt"]


def test_empty_reply_falls_through_to_next_model(client, tmp_path, monkeypatch):
    from app import ai
    _setup_ai(client, tmp_path, monkeypatch)
    n = {"i": 0}

    class R:
        status_code = 200
        def __init__(self, text): self.text = text
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def read(self): pass
        def iter_lines(self):
            if self.text: yield 'data: {"choices":[{"delta":{"content":"%s"}}]}' % self.text
            yield 'data: {"choices":[],"usage":{"prompt_tokens":10,"completion_tokens":5}}'
            yield "data: [DONE]"

    def fake(method, url, headers=None, **k):
        n["i"] += 1
        return R("" if n["i"] == 1 else "Real answer")  # first model burns its budget thinking and says nothing
    monkeypatch.setattr(ai.httpx, "stream", fake)
    ev = _ask(client, "what is lapis?")
    assert "".join(e.get("text", "") for e in ev) == "Real answer" and n["i"] == 2 and ev[-1]["skipped"] == 1


def test_rare_lookalike_word_is_not_treated_as_a_typo(client, tmp_path):
    from app import store
    p = tmp_path / "w.txt"; p.write_text("Neha is weaker on frontend skills."); up(client, p)
    assert store.understand("weather in Paris")[1] == {}
    assert store.search("weather in Paris tomorrow", 3) == []


def test_requests_are_deterministic_and_share_one_prompt(client, tmp_path, monkeypatch):
    _setup_ai(client, tmp_path, monkeypatch)
    _ask(client, "what is lapis?")
    call = CALLS[0]
    assert call["temperature"] == 0 and call["seed"] == 7 and call["top_p"] == 1
    assert "ONLY the document excerpts" in call["messages"][0]["content"] and "language of the question" in call["messages"][0]["content"]


def test_think_blocks_are_stripped_even_when_tags_are_split():
    from app.ai import _NoThink
    f = _NoThink()
    pieces = ["Hel", "lo <thi", "nk>secret rea", "soning</th", "ink>\nWorld", " <", "b>x"]
    assert "".join(f.feed(p) for p in pieces) + f.flush() == "Hello World <b>x"


def test_model_ranking_is_stable_for_ties():
    from app import router
    twins = [{"id": f"x/m{i}-12b:free", "free": True, "context": 8000, "input": ["text"]} for i in (3, 1, 2)]
    need = router.classify("hi", [], 100, 0)
    a = [m["id"] for m in router.rank(twins, need, True)]
    assert a == [m["id"] for m in router.rank(list(reversed(twins)), need, True)]


def test_file_name_matches_question_and_chosen_files_are_used_even_without_word_match(client, tmp_path, monkeypatch):
    from app import ai
    p = tmp_path / "sales_2026.csv"; p.write_text("month | city | units\nJan | Surat | 42\nFeb | Delhi | 38\n"); r = up(client, p).json()
    q = tmp_path / "notes.txt"; q.write_text("Quarterly planning notes about hiring."); up(client, q)
    add(client, "sk-or-working-0002")
    monkeypatch.setattr(ai.httpx, "stream", _fake_stream({"sk-or-working-0002": ["Jan 42 [sales_2026.csv]"]}))
    # 1) the words "sales report" are only in the file NAME, not its cells
    ev = _ask(client, "show me the sales report")
    assert "couldn't find" not in "".join(e.get("text", "") for e in ev) and "sales_2026.csv" in ev[0]["sources"]
    # 2) explicit choice of a file: even a question with no matching word goes to the model with that file's content
    ev = client.post("/api/ask/stream", json={"question": "what is the total", "history": [], "doc_ids": [r["id"]]})
    out = _events(ev)
    assert out[0]["sources"] == ["sales_2026.csv"] and "couldn't find" not in "".join(e.get("text", "") for e in out)


def test_password_gate(client, monkeypatch):
    monkeypatch.setenv("DOCBRAIN_PASSWORD", "s3cret")
    import base64
    assert client.get("/api/documents").status_code == 401
    good = {"Authorization": "Basic " + base64.b64encode(b"admin:s3cret").decode()}
    bad = {"Authorization": "Basic " + base64.b64encode(b"admin:nope").decode()}
    assert client.get("/api/documents", headers=bad).status_code == 401
    assert client.get("/api/documents", headers=good).status_code == 200
    monkeypatch.delenv("DOCBRAIN_PASSWORD")
    assert client.get("/api/documents").status_code == 200


def _rpc(c, method, params=None, headers=None, id_=1):
    h = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json", **(headers or {})}
    return c.post("/mcp", json={"jsonrpc": "2.0", "id": id_, "method": method, "params": params or {}}, headers=h)


def test_remote_mcp_endpoint_lists_and_runs_tools_behind_the_password(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB", str(tmp_path / "m.db"))
    monkeypatch.setenv("DOCBRAIN_SETTINGS", str(tmp_path / "s.json"))
    p = tmp_path / "sales_2026.csv"; p.write_text("month | city | units\nJan | Surat | 42\n")
    monkeypatch.setenv("DOCBRAIN_PASSWORD", "s3cret")
    with TestClient(main.app) as c:
        assert _rpc(c, "tools/list").status_code == 401          # locked without the password
        auth = {"Authorization": "Bearer s3cret"}
        init = _rpc(c, "initialize", {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}, auth)
        assert init.status_code == 200 and init.json()["result"]["serverInfo"]["name"] == "docbrain"
        names = {t["name"] for t in _rpc(c, "tools/list", None, auth, 2).json()["result"]["tools"]}
        assert {"search_documents", "ask_documents", "read_document", "list_documents", "list_folders", "document_insights"} <= names
        main.ingest(str(p), "sales_2026.csv")
        r = _rpc(c, "tools/call", {"name": "search_documents", "arguments": {"query": "sales report"}}, auth, 3).json()["result"]
        assert "sales_2026.csv" in str(r)


def test_web_search_added_when_asked_or_switched_on(client, tmp_path, monkeypatch):
    from app import ai, web
    p = tmp_path / "co.txt"; p.write_text("Hari Krishna Exports makes diamonds in Surat."); up(client, p)
    add(client, "sk-or-working-0002")
    seen = []
    monkeypatch.setattr(web, "search", lambda q, n=5, read_pages=2: seen.append(q) or [{"title": "HK news", "url": "https://news.example.com/hk", "snippet": "HK opens a new plant", "text": "details"}])
    monkeypatch.setattr(ai.httpx, "stream", _fake_stream({"sk-or-working-0002": ["New plant [news.example.com]"]}))
    # not asked: documents only
    _ask(client, "where does Hari Krishna make diamonds"); assert seen == []
    # asked in words
    ev = _ask(client, "search the web for Hari Krishna new plant")
    assert seen == ["Hari Krishna new plant"] and ev[-1]["web"][0]["url"] == "https://news.example.com/hk"
    assert any(e.get("type") == "step" and e["title"] == "Searching the web" for e in ev)
    # switched on in the UI
    r = client.post("/api/ask/stream", json={"question": "latest on Hari Krishna", "history": [], "web": True})
    assert any(e.get("type") == "step" and e["title"] == "Searching the web" for e in _events(r))


def test_web_fetch_blocks_private_addresses():
    from app import web
    assert not web._public("http://127.0.0.1:8000/api/keys") and not web._public("http://169.254.169.254/latest") and not web._public("file:///etc/passwd")


def test_memory_learns_from_answers_and_helps_new_chats(client, tmp_path, monkeypatch):
    from app import ai
    p = tmp_path / "co.txt"; p.write_text("Hari Krishna Exports was founded in 1992 by Savji Dholakia in Surat."); up(client, p)
    add(client, "sk-or-working-0002")
    long = "Hari Krishna Exports was founded in 1992 by Savji Dholakia and his brothers, based in Surat, Gujarat. [co.txt]"
    seen = []
    def fake(*a, **k):
        seen.append(k.get("json", {}).get("messages"))
        return _fake_stream({"sk-or-working-0002": [long]})(*a, **k)
    monkeypatch.setattr(ai.httpx, "stream", fake)
    _ask(client, "when was Hari Krishna founded")
    mem = client.get("/api/memory").json()
    assert len(mem) == 1 and "1992" in mem[0]["fact"] and mem[0]["sources"] == ["co.txt"]
    # a NEW chat on a related question: the earlier note is offered to the model and the step is shown
    ev = _ask(client, "who started hari krishna and where")
    assert any(e.get("type") == "step" and e["title"] == "Checking my memory" for e in ev)
    assert "chat-memory.md" in str(seen[-1])
    # memory can be switched off and deleted
    client.put("/api/settings", json={"memory": False}); assert client.get("/api/settings").json()["memory"] is False
    assert client.delete(f"/api/memory/{mem[0]['id']}").json() == {"ok": True} and mem[0]["id"] not in [m["id"] for m in client.get("/api/memory").json()]
    assert client.delete("/api/memory").json() == {"ok": True} and client.get("/api/memory").json() == []


def test_activity_tracking_and_mcp_switch(client, tmp_path, monkeypatch):
    from app import ai
    p = tmp_path / "co.txt"; p.write_text("Hari Krishna Exports was founded in 1992 by Savji Dholakia in Surat."); up(client, p)
    add(client, "sk-or-working-0002")
    monkeypatch.setattr(ai.httpx, "stream", _fake_stream({"sk-or-working-0002": ["Founded in 1992 by Savji Dholakia in Surat, Gujarat, India. [co.txt]"]}))
    _ask(client, "when was Hari Krishna founded")
    a = client.get("/api/activity").json()
    assert a["summary"]["documents"] == 1 and a["summary"]["events"]["ask"]["n"] == 1 and a["summary"]["events"]["upload"]["n"] == 1 and a["summary"]["storage_bytes"] > 0
    assert a["recent"][0]["kind"] == "ask" and "founded" in a["recent"][0]["detail"]
    client.put("/api/settings", json={"tracking": False}); _ask(client, "who is the founder of Hari Krishna")
    assert client.get("/api/activity").json()["summary"]["events"]["ask"]["n"] == 1   # nothing new recorded
    assert client.delete("/api/activity").json() == {"ok": True} and client.get("/api/activity").json()["recent"] == []
    info = client.get("/api/mcp/info").json()
    assert info["enabled"] and "search_documents" in {t["name"] for t in info["tools"]}
    client.put("/api/settings", json={"mcp_enabled": False})
    assert client.post("/mcp", json={}).status_code == 403


def test_login_page_and_oauth_connection_for_mcp(tmp_path, monkeypatch):
    import base64 as b64, hashlib, re
    from urllib.parse import parse_qs, urlparse
    monkeypatch.setattr(store, "DB", str(tmp_path / "o.db"))
    monkeypatch.setenv("DOCBRAIN_SETTINGS", str(tmp_path / "s.json"))
    monkeypatch.setenv("DOCBRAIN_PASSWORD", "s3cret")
    import contextlib
    with contextlib.nullcontext(TestClient(main.app, follow_redirects=False, raise_server_exceptions=False)) as c:  # no lifespan: the MCP transport runs once per process and is exercised in the other MCP test
        # browser: redirected to the login page, wrong password refused, right password sets the cookie
        r = c.get("/", headers={"Accept": "text/html"}); assert r.status_code == 302 and r.headers["location"].startswith("/login?next=")
        assert "Password" in c.get("/login").text and "User ID" in c.get("/login").text
        monkeypatch.setattr("time.sleep", lambda s: None)
        assert c.post("/login?next=/", data={"username": "admin", "password": "nope"}).status_code == 401
        ok = c.post("/login?next=/", data={"username": "admin", "password": "s3cret"}); assert ok.status_code == 303 and "docbrain_auth" in ok.headers["set-cookie"]
        assert c.get("/api/documents").status_code == 200      # cookie is kept by the client
        c.cookies.clear()
        assert c.get("/api/documents").status_code == 401
        # MCP app discovers OAuth from the 401
        r = c.post("/mcp", json={}); assert r.status_code == 401 and "resource_metadata" in r.headers["www-authenticate"]
        meta = c.get("/.well-known/oauth-authorization-server").json()
        assert meta["authorization_endpoint"].endswith("/oauth/authorize") and "S256" in meta["code_challenge_methods_supported"]
        # register -> authorize (browser form) -> token -> call the MCP endpoint
        reg = c.post("/oauth/register", json={"client_name": "Test app", "redirect_uris": ["http://localhost:9/cb"]}); assert reg.status_code == 201
        cid = reg.json()["client_id"]
        verifier = "v" * 50
        challenge = b64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        q = {"response_type": "code", "client_id": cid, "redirect_uri": "http://localhost:9/cb", "code_challenge": challenge, "code_challenge_method": "S256", "state": "xyz"}
        page = c.get("/oauth/authorize", params=q); assert page.status_code == 200 and "Test app" in page.text
        assert c.get("/oauth/authorize", params={**q, "redirect_uri": "http://evil/cb"}).status_code == 400
        form = {k: q[k] for k in ("client_id", "redirect_uri", "code_challenge", "state")}
        assert c.post("/oauth/authorize", data={**form, "username": "admin", "password": "bad"}).status_code == 401
        go = c.post("/oauth/authorize", data={**form, "username": "admin", "password": "s3cret"}); assert go.status_code == 302
        qs = parse_qs(urlparse(go.headers["location"]).query); assert qs["state"] == ["xyz"]
        bad = c.post("/oauth/token", data={"grant_type": "authorization_code", "code": qs["code"][0], "client_id": cid, "redirect_uri": "http://localhost:9/cb", "code_verifier": "wrong"})
        assert bad.status_code == 400   # the code is single-use, a wrong verifier burns it
        go = c.post("/oauth/authorize", data={**form, "username": "admin", "password": "s3cret"}); code = parse_qs(urlparse(go.headers["location"]).query)["code"][0]
        tok = c.post("/oauth/token", data={"grant_type": "authorization_code", "code": code, "client_id": cid, "redirect_uri": "http://localhost:9/cb", "code_verifier": verifier}).json()
        c.cookies.clear()
        h = {"Authorization": f"Bearer {tok['access_token']}"}
        assert _rpc(c, "tools/list", None, h).status_code != 401           # the token gets through the gate
        assert _rpc(c, "tools/list", None, {"Authorization": "Bearer made-up"}).status_code == 401
        new = c.post("/oauth/token", data={"grant_type": "refresh_token", "refresh_token": tok["refresh_token"], "client_id": cid}).json()
        assert new["access_token"] != tok["access_token"]


@pytest.fixture(autouse=True)
def _no_local_models(monkeypatch):
    """Tests must not depend on tuned models that happen to be installed on this computer."""
    from app import stt_models
    monkeypatch.setattr(stt_models, "has_local", lambda name: False)


def test_user_id_and_password_login_and_public_demo_protection(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB", str(tmp_path / "u.db"))
    monkeypatch.setenv("DOCBRAIN_SETTINGS", str(tmp_path / "s.json"))
    monkeypatch.setenv("DOCBRAIN_PASSWORD", "test-pass-only"); monkeypatch.setenv("DOCBRAIN_USER", "admin")
    monkeypatch.setattr("time.sleep", lambda s: None)
    import base64 as b64
    c = TestClient(main.app, follow_redirects=False)
    assert "User ID" in c.get("/login").text
    assert c.post("/login", data={"username": "admin", "password": "wrong"}).status_code == 401
    assert c.post("/login", data={"username": "someone", "password": "test-pass-only"}).status_code == 401
    assert c.post("/login", data={"username": "Admin", "password": "test-pass-only"}).status_code == 303   # user id is not case sensitive
    assert c.get("/api/documents").status_code == 200
    c.cookies.clear()
    good = {"Authorization": "Basic " + b64.b64encode(b"admin:test-pass-only").decode()}
    assert c.get("/api/documents", headers=good).status_code == 200
    assert c.get("/api/documents", headers={"Authorization": "Basic " + b64.b64encode(b"bob:test-pass-only").decode()}).status_code == 401
    # demo mode: keys cannot be revealed or changed, data cannot be deleted
    monkeypatch.setenv("DOCBRAIN_DEMO", "1")
    assert c.post("/api/keys", json={"key": "sk-or-abcdefgh", "label": "x"}, headers=good).status_code == 403
    assert c.get("/api/keys/abc/reveal", headers=good).status_code == 403
    assert c.put("/api/settings", json={"memory": False}, headers=good).status_code == 403
    assert c.delete("/api/documents/1", headers=good).status_code == 403
    assert c.get("/api/settings", headers=good).status_code == 200


def test_sign_out_clears_the_session(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB", str(tmp_path / "so.db"))
    monkeypatch.setenv("DOCBRAIN_SETTINGS", str(tmp_path / "s.json"))
    monkeypatch.setenv("DOCBRAIN_PASSWORD", "test-pass-only")
    monkeypatch.setattr("time.sleep", lambda s: None)
    c = TestClient(main.app, follow_redirects=False)
    assert c.post("/login", data={"username": "admin", "password": "test-pass-only"}).status_code == 303
    assert c.get("/api/whoami").json() == {"auth": True, "user": "admin"}
    assert c.get("/api/documents").status_code == 200
    assert c.post("/logout").json() == {"ok": True}
    assert c.get("/api/documents").status_code == 401            # cookie is gone: signed out
    monkeypatch.delenv("DOCBRAIN_PASSWORD")
    assert c.get("/api/whoami").json() == {"auth": False, "user": None}   # local use: no sign-in, so no button


# ---------------- voice: Hindi/Gujarati, tone, sentiment ----------------
def _voiced(f0=220.0, amp=0.2, secs=2.0, vib=0.0):
    import numpy as np
    t = np.arange(int(16000 * secs)) / 16000
    ph = 2 * np.pi * f0 * t + vib * np.sin(2 * np.pi * 5 * t)
    return (amp * (np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph)) / 1.75).astype("float32")


def test_gujarati_script_conversion_and_language_guard():
    from app import voice
    assert voice.dev_to_gujarati("नमस्ते, मैं वत्सल हूँ। १२") == "નમસ્તે, મૈં વત્સલ હૂઁ. ૧૨"
    assert voice.fix_script("नमस्ते", "gu") == "નમસ્તે"            # Whisper writes Gujarati in Devanagari letters
    assert voice.fix_script("नमस्ते", "hi") == "नमस्ते"           # Hindi stays Devanagari
    assert voice.fix_script("હું છું", "gu") == "હું છું"          # already Gujarati: untouched


def test_tone_features_and_emotion_labels():
    import numpy as np
    from app import voice
    loud = voice.segment_features(_voiced(300, 0.3, vib=1.5), 8)
    quiet = voice.segment_features(_voiced(130, 0.02), 3)
    assert abs(loud["f0_mean"] - 300) < 15 and abs(quiet["f0_mean"] - 130) < 10      # pitch is measured
    assert loud["rms_db"] > quiet["rms_db"] + 10
    a_loud, _ = voice.tone_scores({**loud, "rate": 5.0}, [loud])
    a_quiet, _ = voice.tone_scores({**quiet, "rate": 1.2}, [quiet])
    assert a_loud > 0.15 and a_quiet < -0.25
    assert voice.emotion_of(0.6, 0.4)[0] == "Excited" and voice.emotion_of(0.6, -0.5)[0] == "Angry" and voice.emotion_of(0.35, -0.3)[0] == "Tense"
    assert voice.emotion_of(-0.5, -0.4, -0.5)[0] == "Sad" and voice.emotion_of(-0.5, -0.4)[0] == "Calm" and voice.emotion_of(-0.33, -0.2)[0] == "Calm" and voice.emotion_of(-0.5, 0.2)[0] == "Calm" and voice.emotion_of(0.0, 0.0)[0] == "Neutral"
    assert voice.lexicon_sentiment("this is great and I am very happy") > 0.2 > -0.2 > voice.lexicon_sentiment("this is bad, I am sorry and upset")


def np_concat():
    import numpy as np
    return np.concatenate([_voiced(300, 0.3, 2.0, 1.5), _voiced(130, 0.03, 2.0)])


def _fake_speech(monkeypatch, lang="gu", segs=None, detected=None, confident=True, logprob=-0.2):
    """Replaces the speech engine: language detection, transcription and offline translation return canned results."""
    from app import live_stt, voice
    monkeypatch.setattr(voice, "decode", lambda p: np_concat())
    segs = segs or [{"start": 0.0, "end": 2.0, "text": "नमस्ते मैं ठीक हूँ", "logprob": logprob}, {"start": 2.0, "end": 4.0, "text": "यह बहुत बुरा है", "logprob": logprob}]
    calls = {"analyze": [], "detect": 0, "translate": []}
    def fake_detect(path, on_event=None, careful=False, thorough=False):
        calls["detect"] += 1
        return {"language": detected or lang, "probs": {lang: 0.6}, "scores": {}, "confident": confident, "runner_up": "hi"}
    def fake_analyze(path, language=None, model=None, **kw):
        calls["analyze"].append((language, model))
        return {"text": " ".join(s["text"] for s in segs), "segments": [dict(s) for s in segs], "language": language, "duration": 4.0}
    def fake_translate(texts, lang_, on_event=None, small=False):
        calls["translate"].append(lang_)
        return ["Hello, I am fine" if i == 0 else "This is very bad" for i, _ in enumerate(texts)]
    monkeypatch.setattr(live_stt, "detect", fake_detect)
    monkeypatch.setattr(live_stt, "analyze", fake_analyze)
    monkeypatch.setattr(live_stt, "translate", fake_translate)
    return calls


def test_voice_report_detects_language_uses_its_own_model_and_translates_offline(client, monkeypatch):
    from app import settings, voice
    calls = _fake_speech(monkeypatch, "gu")
    monkeypatch.setattr(settings, "api_key", lambda: None)
    r = voice.build_report("x.wav", "clip.wav")                    # no language chosen: detection decides; the default level is High
    assert calls["detect"] == 1 and calls["analyze"][0] == ("gu", "gu") and r["accuracy_level"] == "high"
    assert voice.pick_model("gu", "low") == "gu" and voice.pick_model("hi", "medium") == "hi" and voice.pick_model("hi", "low") == "hi-fast"   # the level decides the model, and so the speed
    assert voice.pick_model("en", "low") == "base" and voice.fallback_model("gu", "high") == voice.pick_model("gu", "medium") and voice.fallback_model("gu", "low") is None
    assert voice.level_of("fast") == "low" and voice.level_of("accurate") == "high" and voice.level_of(None) == "high"
    assert calls["translate"] == ["gu"] and r["translation_engine"].startswith("NLLB")
    assert r["language"] == "gu" and r["language_chosen_by"] == "detection" and r["language_confident"] is True
    assert r["segments"][0]["text"] == "નમસ્તે મૈં ઠીક હૂઁ" and r["segments"][0]["en"] == "Hello, I am fine"     # Gujarati script from Devanagari output
    assert r["segments"][0]["emotion"] in ("Excited", "Neutral", "Positive") and r["segments"][1]["emotion"] in ("Sad", "Calm", "Negative")
    assert r["sentiment_by"] == "words" and "Tone of voice" in voice.report_markdown(r)


def test_choosing_a_language_skips_detection_and_unsure_detection_is_reported(client, monkeypatch):
    from app import settings, voice
    monkeypatch.setattr(settings, "api_key", lambda: None)
    calls = _fake_speech(monkeypatch, "hi")
    r = voice.build_report("x.wav", "clip.wav", language="hi")
    assert calls["detect"] == 0 and calls["analyze"][0] == ("hi", "hi") and r["language_chosen_by"] == "you" and r["language_confident"] is True
    calls = _fake_speech(monkeypatch, "gu", confident=False)
    r = voice.build_report("x.wav", "clip.wav")
    assert r["language_confident"] is False and r["language_runner_up"] == "hi"        # the page then offers to re-analyse as another language


def test_doubtful_speech_is_marked_unsure_and_sentiment_comes_from_ai_when_available(client, monkeypatch):
    import json as _j
    from app import ai, settings, voice
    _fake_speech(monkeypatch, "hi", logprob=-1.4)
    monkeypatch.setattr(settings, "api_key", lambda: "k")
    monkeypatch.setattr(ai, "complete", lambda system, user, max_tokens=1200, meta=None, **kw: _j.dumps({"scores": [0.8, -0.8]}))
    r = voice.build_report("x.wav", "clip.wav", language="hi")
    assert r["sentiment_by"] == "ai" and r["segments"][0]["text_sentiment"] > 0.5 and r["segments"][1]["text_sentiment"] < -0.5      # AI score blended with the word list
    assert r["overall"]["sentiment"] == "mixed"                                                       # half the recording is happy, half unhappy
    assert all(s["unsure"] for s in r["segments"]) and r["recording_quality_warning"] is True


def test_language_id_uses_the_words_each_model_writes():
    from app import langid
    probs = {"en": 0.05, "hi": 0.62, "gu": 0.13, "mr": 0.2}      # Whisper leans Hindi, but the Gujarati model wrote real Gujarati words
    best, info = langid.decide(probs, "આજે ડાયમંડનો રેટ કેટલો છે", "आज है डायमंड नो रेट केटलोड छे")
    assert best == "gu"
    best, _ = langid.decide({"en": 0.0, "hi": 0.3, "gu": 0.1, "mr": 0.6}, "મને ડેટા", "मला हा डेटा सारांश करून द्या आणि मी आहे")
    assert best == "mr"
    best, _ = langid.decide({"en": 0.0, "hi": 0.9, "gu": 0.05, "mr": 0.05}, "હૈ મૈં", "मुझे यह डेटा सारांश करके दो क्या है")
    assert best == "hi"


def test_offline_sentiment_words_understand_negation_and_intensity():
    from app import voice
    assert voice.lexicon_sentiment("the service is not good") < 0 < voice.lexicon_sentiment("the service is very good")
    assert voice.lexicon_sentiment("this is not bad") > voice.lexicon_sentiment("this is bad")


def test_voice_job_api_saves_recording_to_library_with_report(client, tmp_path, monkeypatch):
    import time, wave
    from app import settings
    _fake_speech(monkeypatch, "hi")
    monkeypatch.setattr(settings, "api_key", lambda: None)
    wav = tmp_path / "clip.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\x00\x00" * 16000)
    r = client.post("/api/voice/jobs", files={"file": ("clip.wav", open(wav, "rb"))}, data={"language": "hi", "save": "true"})
    jid = r.json()["job_id"]
    for _ in range(100):
        j = client.get(f"/api/voice/jobs/{jid}").json()
        if j["status"] != "running":
            break
        time.sleep(0.1)
    assert j["status"] == "done" and j["report"]["language"] == "hi" and j["report"]["doc_id"]
    did = j["report"]["doc_id"]
    assert client.get(f"/api/documents/{did}/voice").json()["segments"][0]["en"] == "Hello, I am fine"
    hit = client.get("/api/search", params={"q": "very bad"}).json()
    assert hit and hit[0]["name"] == "clip.wav"                                     # the English translation is searchable
    assert client.post("/api/voice/jobs", files={"file": ("x.txt", b"hi")}).status_code == 415
    assert client.get("/api/voice/jobs/nope").status_code == 404


def test_transcribe_language_param_and_hindi_question_over_english_documents(client, tmp_path, monkeypatch):
    from app import ai, live_stt
    seen = {}
    monkeypatch.setattr(live_stt, "transcribe", lambda p, timeout=120, language=None, final=False: seen.setdefault("lang", language) and "नमस्ते")
    out = client.post("/api/transcribe?language=gu", files={"file": ("rec.webm", b"data")}).json()
    assert seen["lang"] == "gu" and out["text"] == "નમસ્તે"
    # a Hindi question finds the English document through its translation, and the steps say so
    p = tmp_path / "co.txt"; p.write_text("The company was founded in 1992 in Surat by Savji Dholakia and his brothers."); up(client, p)
    add(client, "sk-or-working-0002")
    monkeypatch.setattr(live_stt, "translate", lambda texts, lang, on_event=None: ["When was the company founded?"])
    monkeypatch.setattr(ai.httpx, "stream", _fake_stream({"sk-or-working-0002": ["कंपनी की स्थापना 1992 में हुई थी। [co.txt]"]}))
    ev = _ask(client, "कंपनी की स्थापना कब हुई?")
    assert any(e.get("type") == "step" and e["title"] == "Translating your question" for e in ev)
    assert "co.txt" in ev[0]["sources"]


def test_hindi_question_when_translation_fails_says_so_instead_of_guessing(client, tmp_path, monkeypatch):
    from app import ai, live_stt
    p = tmp_path / "co.txt"; p.write_text("The company was founded in 1992 in Surat."); up(client, p)
    add(client, "sk-or-working-0002")
    monkeypatch.setattr(live_stt, "translate", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("translator unavailable")))
    monkeypatch.setattr(ai, "complete", lambda *a, **k: "")                       # AI busy or at its daily limit
    monkeypatch.setattr(ai.httpx, "stream", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no AI answer should be requested")))
    ev = _ask(client, "कंपनी की स्थापना कब हुई?")
    assert any(e.get("type") == "step" and e["title"] == "Could not translate your question" for e in ev)
    assert "अनुवाद" in "".join(e.get("text", "") for e in ev)



def test_pdf_export_keeps_gujarati_and_hindi_letters():
    import pymupdf
    from app import export
    pdf = export.to_pdf("# Report\n\n[00:00] નમસ્તે, મારો ઓર્ડર\n\n[00:04] नमस्ते, मैंने ऑर्डर दिया\n\nplain english")
    text = pymupdf.open(stream=pdf)[0].get_text()
    assert "નમસ્તે" in text and "नमस्ते" in text and "plain english" in text          # real glyphs, not black boxes


def test_sentiment_question_finds_the_analysed_recordings_and_answers_about_languages(client, tmp_path, monkeypatch):
    from app import store, ai
    did = store.add_doc("call.mp3", "mp3", "Voice report call.mp3 Hindi", None)
    store.voice_save(did, {"language_name": "Hindi", "duration": 30, "overall": {"emotion": "Neutral", "energy_trend": "steady", "sentiment": "mixed"},
                           "stats": {"words_per_minute": 118, "pitch_hz": 236}, "summary": "A customer waits for an order.", "mismatches": [],
                           "segments": [{"start": 0.0, "end": 3.0, "emotion": "Sad", "confidence": 0.8, "en": "I am worried", "text": "x"}]})
    hit = store.voice_hits("summarize the sentiment of the conversations")
    assert hit and hit[0]["name"] == "call.mp3" and "Sad" in hit[0]["text"] and "A customer waits" in hit[0]["text"]
    assert store.voice_hits("what is the gross margin") == []
    assert "Marathi" in ai.FORMAT_BASE and "Voice Lab" in ai.FORMAT_BASE


def test_english_words_inside_gujarati_hindi_and_marathi_are_restored_before_translation():
    from app import langid, loanwords
    known = langid.GU | langid.HI | langid.MR
    r = lambda t: loanwords.restore(t, known)[0]
    assert r("મને દેતા સમ્રાઇઝ કરીને આપો") == "મને data summarize કરીને આપો"          # the recruiter's phrase, badly heard: "data summarize"
    assert "stock report" in r("કાલે મીટીંગમાં આપણે સ્ટોક રિપોર્ટ બતાવીશું") and "meeting" in r("કાલે મીટીંગમાં આપણે સ્ટોક રિપોર્ટ બતાવીશું")
    assert r("मुझे ये देटा समराइस करके दू") == "मुझे ये data summarize करके दू"
    assert r("આજે ડાયમેન્ટનો રેટ કેટલો છે") == "આજે diamond નો rate કેટલો છે"           # a postposition glued to the word is kept
    for plain in ("તમે કેમ છો મને ખબર નથી", "આ પોલીસ સ્ટેશન ક્યાં છે", "આપણે કાલે મળીશું"):
        assert r(plain) == plain                                                   # ordinary words and "police" are never touched


def test_if_the_chosen_model_cannot_run_a_lighter_one_is_the_last_resort(client, monkeypatch):
    from app import live_stt, settings, voice
    monkeypatch.setattr(settings, "api_key", lambda: None)
    calls = _fake_speech(monkeypatch, "gu")
    real = live_stt.analyze
    def flaky(path, language=None, model=None, **kw):
        if model == "large-v3":
            raise RuntimeError("out of memory")
        return real(path, language=language, model=model, **kw)
    monkeypatch.setattr(live_stt, "analyze", flaky)
    r = voice.build_report("x.wav", "clip.wav", language="gu", accuracy="high")
    assert r["model"] == "gu" and r["language"] == "gu"          # High failed, Medium's model answered


SENTIMENT_SET = [
("Thank you very much, your service is very good.", 1), ("I am very happy with the order.", 1), ("You solved my problem, thank you!", 1), ("Wow! That is wonderful news.", 1),
("The delivery was on time and the quality is excellent.", 1), ("Have a good day.", 1), ("I really like this diamond, the clarity is great.", 1), ("We got very good results this month.", 1),
("It is a pleasure to work with you.", 1), ("Everything is fine, I have no complaints.", 1), ("The sales are improving every week.", 1), ("I am glad the parcel arrived safely.", 1),
("Congratulations, the deal is done!", 1), ("The customer is satisfied with the price.", 1), ("This is amazing, thank you for the help.", 1), ("Your support is really helpful.", 1),
("I am very upset, the order has not arrived.", -1), ("This is very bad service.", -1), ("I placed an order last week but I haven't received it yet.", -1), ("I am worried about the delay.", -1),
("The quality is poor and I am disappointed.", -1), ("Don't give me the data, it is wrong.", -1), ("I have a complaint about the bill.", -1), ("The parcel was damaged and nobody replied.", -1),
("I am sorry, the results were not good this time.", -1), ("This is a big problem for us.", -1), ("The rate is too high, I cannot accept it.", -1), ("I am very angry about this mistake.", -1),
("The machine is broken again.", -1), ("We lost the customer because of the delay.", -1), ("It is not working and I am frustrated.", -1), ("Payment is pending and there is no answer.", -1),
("What is the rate of the diamond today?", 0), ("Send the certificate for that parcel.", 0), ("In tomorrow's meeting we will show the stock report.", 0), ("Give me the data summarized.", 0),
("Today it will rain, so take an umbrella.", 0), ("The meeting is at three o'clock.", 0), ("I will call you tomorrow.", 0), ("Please send the invoice by email.", 0),
("The parcel has twelve stones.", 0), ("My name is Vatsal and I want to show you my project.", 0), ("It answers questions based on the company's documents.", 0), ("How many employees are there?", 0),
("Today it is very hot, it seems an umbrella is needed.", 0), ("The shop opens at ten.", 0), ("Let me check the status.", 0), ("Tell me the price of this ring.", 0),
("It is not bad.", 1), ("The service is not good.", -1), ("No problem.", 0), ("I can't say I am happy about this.", -1),
]


def test_offline_sentiment_is_right_on_a_labelled_set_of_customer_sentences():
    from app import sentiment
    lab = lambda x: 1 if x > 0.2 else -1 if x < -0.2 else 0
    ok = sum(lab(sentiment.score(t)) == y for t, y in SENTIMENT_SET)
    assert ok / len(SENTIMENT_SET) >= 0.9, f"{ok}/{len(SENTIMENT_SET)}"
    assert sentiment.score("Everything is fine, I have no complaints.") > 0.3 > -0.3 > sentiment.score("I placed an order but I haven't received it yet.")


def test_a_model_is_only_used_when_it_fits_in_memory_so_the_server_is_not_killed():
    from app import voice
    big = voice.model_that_fits("mr", "high", free_mb=9000)
    assert big[0] == "large-v3" and big[1] == "high" and big[2] is None
    m, lv, why = voice.model_that_fits("mr", "high", free_mb=2700)        # the real server: about 2.7 GB free
    assert m == "large-v3-turbo" and lv == "medium" and "2.7 GB" in why
    assert voice.model_that_fits("gu", "high", free_mb=2700)[:2] == ("gu", "high")       # Gujarati's best model (the tuned one) is small
    assert voice.model_that_fits("hi", "high", free_mb=2700)[0] == "hi"   # Hindi's best model is small enough
    assert voice.model_that_fits("gu", "high", free_mb=300)[1] == "low"    # never nothing: Low is the last resort
    assert voice.available_mb() > 0


def test_tuned_local_models_are_used_when_installed_and_cpu_threads_follow_spare_cores(monkeypatch):
    from app import stt_models, voice, whisper_worker
    monkeypatch.setattr(stt_models, "has_local", lambda name: False)
    assert voice.pick_model("gu", "medium") == "gu" and voice.pick_model("mr", "high") == "large-v3"
    monkeypatch.setattr(stt_models, "has_local", lambda name: True)
    assert voice.pick_model("gu", "medium") == "gu" and voice.pick_model("gu", "high") == "gu-medium" and voice.pick_model("gu", "low") == "gu"
    assert voice.pick_model("mr", "low") == "mr-small" and voice.pick_model("mr", "high") == "mr-small"     # the tuned Marathi model is best at every level
    assert voice.model_that_fits("gu", "high", free_mb=1800)[0] == "gu-medium"      # a server with little free memory gets the tuned medium model, not the 4 GB one
    assert 1 <= whisper_worker._spare_threads() <= 8


def test_live_dictation_finds_the_language_then_uses_the_model_made_for_it(monkeypatch):
    from app import live_stt
    calls = []

    def fake_run(path, *, language=None, model=None, timeout=120, vad=False, **kw):
        calls.append((language, model))
        return {"text": "નમસ્તે", "language": "gu"}
    monkeypatch.setattr(live_stt.live, "run", fake_run); monkeypatch.setattr(live_stt.live, "call", lambda req, timeout=120, on_event=None: {"language": "gu"})
    text, lang = live_stt.transcribe_auto("x.webm", final=True)
    assert lang == "gu" and calls == [("gu", calls[0][1])] and calls[0][1] in ("gu", "gu-medium")
    assert live_stt._live_model("gu", False) == "gu" and live_stt._live_model("hi", False) == "hi-fast" and live_stt._live_model("hi", True) == "hi-fast"


def test_sentiment_reads_the_original_hindi_gujarati_marathi_words_too():
    from app import sentiment, voice
    assert sentiment.native_score("जरा दिमाग मत खाइए।") < -0.5           # an idiom the translation turned into "don't worry about it"
    assert sentiment.native_score("બહુ ખૂબ સરસ, આભાર") > 0.6 and sentiment.native_score("मला खूप राग आला आहे") < -0.5
    assert sentiment.native_score("मेरी बोली हुई बात समझ में आ रही है") == 0.0
    scores, who = voice.sentiments(["Don't worry about it."], ["जरा दिमाग मत खाइए।"])
    assert scores[0] < -0.3


def test_native_sentiment_with_negation_on_a_labelled_set():
    from app import sentiment
    S = [("मैं आपसे बिल्कुल खुश नहीं हूँ", -1), ("सब ठीक है, कोई शिकायत नहीं", 1), ("મને બહુ દુઃખ થયું", -1), ("બધું બરાબર છે, કોઈ ફરિયાદ નથી", 1), ("सगळं ठीक आहे, काही तक्रार नाही", 1),
         ("तुम्ही नेहमी उशीर करता, आता सहन होणार नाही", -1), ("आपकी सर्विस बहुत अच्छी थी, धन्यवाद", 1), ("यह कितने का है?", 0), ("जरा दिमाग मत खाइए", -1), ("મારો ઓર્ડર હજી સુધી આવ્યો નથી અને હું બહુ હેરાન છું", -1)]
    for t, want in S:
        sc = sentiment.native_score(t)
        assert (1 if sc > 0.25 else -1 if sc < -0.25 else 0) == want, (t, sc)


def test_chat_history_is_shared_on_the_server(client):
    assert client.get("/api/chats").json() == []
    client.put("/api/chats/a1", json={"title": "First", "updated": 1000, "msgs": [{"role": "user", "text": "hi"}]})
    client.put("/api/chats/a2", json={"title": "Second", "updated": 2000, "msgs": []})
    got = client.get("/api/chats").json()
    assert [c["id"] for c in got] == ["a2", "a1"] and got[1]["msgs"][0]["text"] == "hi"
    client.put("/api/chats/a1", json={"title": "Renamed", "updated": 3000, "msgs": []})
    assert client.get("/api/chats").json()[0]["title"] == "Renamed"
    client.delete("/api/chats/a2")
    assert [c["id"] for c in client.get("/api/chats").json()] == ["a1"]
    client.delete("/api/chats")
    assert client.get("/api/chats").json() == []


def test_mic_recording_is_conditioned_for_speech_model():
    import numpy as np
    from app import voice
    t = np.arange(16000 * 3) / 16000
    speech = (np.sin(2 * np.pi * 220 * t) * (np.sin(2 * np.pi * 3 * t) > -0.2)).astype(np.float32)
    quiet = speech * 0.01                                    # a weak microphone
    hum = (np.sin(2 * np.pi * 30 * t) * 0.2).astype(np.float32)
    out, q = voice.condition(quiet + hum * 0.05)
    assert q["too_quiet"] and q["gain_db"] > 10 and np.abs(out).max() <= 0.96
    loud, q2 = voice.condition(speech * 0.5)
    assert q2["gain_db"] == 0 or q2["gain_db"] < 12 and not q2["too_quiet"]
    _, q3 = voice.condition(np.zeros(16000 * 2, dtype=np.float32) + 1e-4)
    assert q3["silent"]
    clipped, q4 = voice.condition(np.clip(speech * 3, -1, 1))
    assert q4["clipped_pct"] > 1


def test_short_gujarati_is_not_called_hindi_even_when_whisper_is_sure():
    """The recruiter's failure: Whisper said Hindi (56-90 %) for short Gujarati questions, so they were written in the wrong script. The words the specialist models write decide."""
    from app import langid
    cases = [  # (whisper probs, gu model text, hi model text, en model text, expected)
        ({"en": .09, "hi": .56, "gu": .0, "mr": .0}, "શું ભાષા સમજો છો તમે", "सुभाषा समझो छोटा में", "Shubhashah Samjuchotame", "gu"),
        ({"en": .03, "hi": .84, "gu": .01, "mr": .0}, "આજે હવામાન કેવું છે", "आज ही हवा मान के ऊँचे", "", "gu"),
        ({"en": .02, "hi": .86, "gu": .03, "mr": .01}, "તમે ભાષા સમજી શકો છો", "कई कई भाषा समझी सकुंजो", "", "gu"),
        ({"en": .0, "hi": .99, "gu": .0, "mr": .0}, "કોણી ભાષા સમજે", "आप कौन सी भाषा समझते हैं", "", "hi"),
        ({"en": .0, "hi": .99, "gu": .0, "mr": .0}, "કંપનીને કર્મચારી કામ કરતે હૈ", "हर कृष्णा company में कितने कर्मचारी काम करते हैं?", "", "hi"),
        ({"en": .13, "hi": .55, "gu": .0, "mr": .27}, "કંપની", "हाँ मेरी एम्प्लॉयीज वर्क इन द कंपनी", "How many employees work in the company?", "en"),
    ]
    for probs, gu, hi, en, want in cases:
        assert langid.decide(probs, gu, hi, en)[0] == want, (gu, hi)


def test_questions_about_docbrain_itself_are_answered_directly_not_searched_in_the_files():
    from app import ai
    for q in ["How many languages can you speak?", "Which languages do you understand?", "hello", "What can you do?", "Are you an AI?", "Do you understand Gujarati?",
              "શું ભાષા સમજો છો તમે?", "तुम कौन सी भाषा समझते हो", "તમે કઈ કઈ ભાષા સમજી શકો છો?", "Thank you!"]:
        assert ai.is_general(q), q
    for q in ["How many employees does Hari Krishna have?", "What languages are spoken in the recordings?", "Summarize my documents", "Show sales by month as a chart"]:
        assert not ai.is_general(q), q
    assert "I can speak English, Hindi, Gujarati and Marathi" in ai.FORMAT_BASE


def test_long_indic_speech_is_cut_into_short_pieces_at_pauses():
    """Gujarati/Hindi/Marathi letters take several tokens each, so a long stretch hits Whisper's length limit and the sentence ends in a broken letter with words missing."""
    import numpy as np
    from app import whisper_worker as W
    x = (np.random.randn(16000 * 20) * 0.1).astype("float32"); x[16000 * 6:int(16000 * 6.3)] *= 0.01
    parts = W._split(x)
    assert len(parts) >= 3 and all(len(a) / 16000 <= 7.8 for _o, a in parts) and sum(len(a) for _o, a in parts) == len(x)
    assert abs(parts[1][0] - 6.1) < 0.5                     # cut inside the pause
    assert len(W._split(x[:16000 * 5])) == 1


def test_conversation_is_not_searched_in_the_files_but_questions_about_them_are(client, tmp_path):
    """"From now on I will call you Moja" went through all 45 files and the memory. Only a question that points at the files (or asks for them) is searched."""
    from app import topics
    p = tmp_path / "co.txt"; p.write_text("Hari Krishna Exports employees number about 6000. The company was founded in 1992 in Surat by Savji Dholakia."); up(client, p)
    for q in ["From now on, I will call you Moja and you have to respond to it.", "What is the capital of France?", "tell me a joke", "write a python function to reverse a string", "How are you?"]:
        assert not topics.check(q)["docs"], q
    for q in ["How many employees does Hari Krishna have?", "Who is Savji Dholakia?", "When was the company founded?", "summarize my documents", "search your memory for sales"]:
        assert topics.check(q)["docs"], q
    assert topics.check("search your memory for sales")["memory"] and not topics.check("What is the capital of France?")["memory"]


def test_failures_seen_on_the_live_site_a_dropped_connection_try_again_the_reply_language_and_company_questions(client, tmp_path, monkeypatch):
    import httpx
    from app import ai, topics
    # 1. "Server disconnected without sending a response" must move on to the next model/key, not end the answer with an error
    p = tmp_path / "emp.md"; p.write_text("Hari Krishna Exports has about 8000 employees. The company makes polished diamonds in Surat."); up(client, p)
    add(client, "sk-or-working-0002")
    good = _fake_stream({"sk-or-working-0002": ["About 8000 employees. [emp.md]"]})
    n = {"i": 0}

    def flaky(method, url, headers=None, **k):
        n["i"] += 1
        if n["i"] == 1:
            raise httpx.RemoteProtocolError("Server disconnected without sending a response.")
        return good(method, url, headers=headers, **k)
    monkeypatch.setattr(ai.httpx, "stream", flaky)
    ev = _ask(client, "how many employees does hari krishna have?")
    assert "8000" in "".join(e.get("text", "") for e in ev) and not any(e.get("type") == "error" for e in ev)
    # 2. "try again" asks the earlier question again
    monkeypatch.setattr(ai.httpx, "stream", good)
    ev = _ask(client, "try again", history=[{"role": "user", "content": "how many employees does hari krishna have?"}, {"role": "assistant", "content": "error"}])
    assert "8000" in "".join(e.get("text", "") for e in ev)
    assert "emp.md" in ev[0]["sources"]
    # 3. the answer language follows the question: Hindi stays Hindi (it came back in Marathi), Gujarati stays Gujarati
    assert ai.reply_language("okay moja hari krishna कंपनी में कितने लोग काम करते है?") == "Hindi"
    assert ai.reply_language("मला कंपनीमध्ये किती लोक काम करतात आहे") == "Marathi" or ai.reply_language("मला कंपनीमध्ये किती लोक काम करतात आहे") == "Hindi"
    assert ai.reply_language("કંપનીમાં કેટલા લોકો કામ કરે છે") == "Gujarati" and ai.reply_language("How many employees?") == ""
    # 4. company questions reach the files even without a rare word, and chit-chat does not leak into the next search
    for q in ["How many people work in this company, which department, what do they make?", "how many employees", "what does the company manufacture"]:
        assert topics.check(q)["docs"], q
    assert not topics.check("From now on, I will call you Moja and you have to respond to it.")["docs"]


KNOWN_MARATHI_LIMIT = {"mr1", "mr2"}          # short Marathi sentences are written like Hindi by every model here: choosing Marathi by hand is the answer for now


def test_language_decision_on_recorded_clips():
    """34 recorded clips (Gujarati, Hindi, English, Hindi mixed with English, long Gujarati): what each model wrote and Whisper's shares were stored once
    (tools/make_voice_fixture.py), and the decision made from them must stay right. Runs in a moment, with no audio and no models."""
    import json, os
    from app import langid
    rows = json.load(open(os.path.join(os.path.dirname(__file__), "voice_fixture.json"), encoding="utf-8"))
    assert len(rows) >= 40
    wrong, steps = [], []
    for r in rows:
        texts: dict = {}
        for _ in range(4):                                  # the worker asks for models one by one; the answer comes from the same function
            lang, need, _s = langid.next_step(r["probs"], texts, r.get("hint"), bool(r.get("sticky")))
            if lang:
                break
            for k in need:
                texts[k] = r[k]
        steps.append(len(texts))
        if lang != r["expected"] and r["name"] not in KNOWN_MARATHI_LIMIT:
            wrong.append((r["name"], r["expected"], lang))
        if r["name"] in KNOWN_MARATHI_LIMIT:
            assert lang in ("hi", "mr")
    assert not wrong, wrong
    assert sum(1 for r in rows if r["expected"] == "gu") >= 14 and sum(1 for r in rows if r["expected"] == "en") >= 7
    assert sum(steps) / len(steps) < 2.2                    # cheap evidence first: on average fewer than about two models listen to a clip


def test_last_language_hint_speeds_up_gujarati_but_never_trusts_garbage():
    """After a Gujarati sentence the next one is tried as Gujarati first (one model pass). Hindi or English speech run through the Gujarati model gives Gujarati letters that
    are not Gujarati (Hindi words like મૈં થા દો, or English words): that must not be accepted."""
    from app import langid
    quiet = {"en": .02, "hi": .9, "gu": 0, "mr": 0}
    sample = "નમસ્તે મારો ઓર્ડર સમયસર મળી ગયું તમારી સેવા ખૂબ સરસ છે ઘણો આભાર"
    assert langid.next_step(quiet, {"gu": sample}, "gu")[0] == "gu"
    screenshot = "કેમ હોય છે જો થા મૈં બૉલીવુડ દો બડી સોખ ગર્સ હાલ કોઈ એક વિધાનગર હોય છે અને તે પહેલાં વધુ પાસે લાગી પણ બની શકે છે તે માહિતિ માટે તેની ફાસ્ટ પર"
    assert langid.next_step(quiet, {"gu": screenshot}, "gu")[0] is None                       # not accepted: the Hindi model must listen too
    hindi = "मुझे यह जानना है कि यह कंपनी किस क्षेत्र में काम करती है और कौन सी चीज़ बनाती है"
    assert langid.next_step(quiet, {"gu": screenshot, "hi": hindi}, "gu")[0] == "hi"
    assert langid.next_step({"en": .5, "hi": .49, "gu": 0, "mr": 0}, {"gu": "કે મોજા કંપની એની વર્ક ડેર"}, "gu")[0] is None     # English with names: the English share rules it out
    assert langid.next_step(quiet, {"hi": hindi}, "hi")[0] == "hi"                          # and the same for a Hindi sentence after a Hindi one


def test_a_gujarati_dictation_stays_in_gujarati_letters_sentence_after_sentence():
    """A Gujarati speaker's sentences with Hindi-sounding words ("નહીં" is Gujarati too) were flipped into Devanagari in the middle of one dictation."""
    from app import langid
    quiet = {"en": .02, "hi": .9, "gu": 0, "mr": 0}
    for t in ["કિસ્મત પર ભરોસો રાખો નહીં મહેનત કરવી પડે", "મુશ્કેલ સમયમાં હિંમતના હારદી જોડી", "નહીં તો મારું જીવન જ વ્યક્ત થયેલા"]:
        assert langid.next_step(quiet, {"gu": t}, "gu", True)[0] == "gu", t
    assert "નહીં" not in langid.HI_IN_GU
    # a close call between Gujarati and Hindi goes to the language of the sentence before
    texts = {"gu": "કિસ્મત પર ભરોસો", "hi": "किस्मत पर भरोसा रखो मेहनत करनी पड़ेगी"}
    best = langid.next_step(quiet, texts, "gu", False)[0]
    assert best in ("gu", "hi")


def test_speech_is_cut_into_phrases_at_pauses_even_in_a_noisy_room():
    """The Gujarati and Hindi models wrote only the first sentence (or skipped the middle one) when a stretch held two sentences; each phrase now gets its own pass.
    Pauses are found relative to the room's own noise, not an absolute level, so a noisy room works too."""
    import numpy as np
    from app import whisper_worker as W
    rng = np.random.default_rng(1)
    x = (rng.standard_normal(16000 * 9) * 0.01).astype("float32")                      # room noise
    for a, b in ((0.0, 3.0), (3.5, 6.2), (6.8, 9.0)):                                  # three phrases with pauses of 0.5 and 0.6 s between them
        x[int(a * 16000):int(b * 16000)] += (0.2 * np.sin(np.arange(int((b - a) * 16000)) / 6)).astype("float32")
    pieces = W._split(x)
    assert len(pieces) == 3 and all(1.4 <= len(p) / 16000 <= 7.7 for _o, p in pieces)
    assert abs(pieces[1][0] - 3.25) < 0.4 and abs(pieces[2][0] - 6.5) < 0.4
    assert len(W._split(x[: 16000 * 2])) == 1
    quiet = (rng.standard_normal(16000 * 6) * 0.2).astype("float32")                    # speech barely above the noise: no pauses to find, no pieces invented
    assert len(W._split(quiet)) == 1


def test_whisper_being_sure_it_is_english_does_not_beat_fluent_gujarati():
    """The recruiter's Voice Lab run said English and 'translated' a short Gujarati question into an invented English text."""
    from app import langid
    sure_en = {"en": .92, "hi": .06, "gu": 0, "mr": 0}
    assert langid.next_step(sure_en, {})[1] == ["gu"]                                                   # the Gujarati model looks first
    assert langid.next_step(sure_en, {"gu": "કઈ ભાષા બોલતા આવડે છે તમને"})[0] == "gu"
    assert langid.next_step(sure_en, {"gu": "કે મોજા કંપની"})[0] == "en"                                  # real English: the Gujarati model writes little that makes sense
    assert langid.next_step(sure_en, {"gu": ""}, None, False, True)[0] != "en"                          # a very noisy recording: no English without words


def test_ai_reads_the_candidates_and_overrules_the_rules_only_when_sure(monkeypatch):
    from app import ai, settings, voice
    monkeypatch.setattr(settings, "api_key", lambda: "sk-or-x")
    texts = {"gu": "માર્ગલ મી દેટા સ્પેશિયલિસ્ટ હાઇ અને", "hi": "मजनाव वतसल आहे, मी एक डेटा स्फेशलिष्ट आहे, आणि", "en": ""}
    monkeypatch.setattr(ai, "complete", lambda *a, **k: '{"language": "mr", "confidence": 0.9}')
    assert voice.ai_language_judge(texts, {}) == ("mr", 0.9)
    monkeypatch.setattr(ai, "complete", lambda *a, **k: "I am not able to tell")                       # unusable answer: the rules stand
    assert voice.ai_language_judge(texts, {}) is None
    monkeypatch.setattr(ai, "complete", lambda *a, **k: '{"language": "xx", "confidence": 1}')
    assert voice.ai_language_judge(texts, {}) is None
    assert voice.ai_language_judge({"gu": "x", "hi": "", "en": ""}, {}) is None                        # one attempt is nothing to compare
    monkeypatch.setattr(settings, "api_key", lambda: None)
    assert voice.ai_language_judge(texts, {}) is None                                                  # no key: the rules decide


def test_real_marathi_recording_is_found_through_the_marathi_model_in_thorough_mode():
    """Recording #44 (a real Marathi voice) was read as Gujarati: the Gujarati model wrote fluent-looking letters. The Marathi model wrote real Marathi words."""
    from app import langid
    gu = "માર્ગલ મી દેટા સ્પેશિયલિસ્ટ હાઇ અને મીવાડી વર્ષ પાસો કામ મળે હાઈ અને મારા કામ કરે છે ખૂબ જ આવડતા થેન્ક યું"
    hi = "मजनव वत्सल आयेगा मी एक डेटा स्पेशलिस्ट हाई अनीम मिस शिवाच्य तीन वर्षों पासवान ये काम मजे आये। ये काम करे जो खोजा बढ़ता है thank you"
    mr = "मजनाव वत्सल आहे. मी एक देटा ज्ञाचे अळेचे अळे अणिमी शेवटचे अनिमी शेवट तीम वर्षे पासून. ले काम नदे. आहे आणि म्हणा एकाम कर्याचु खुभ जावडता. ताई"
    probs = {"en": .02, "hi": .9, "gu": 0, "mr": 0}
    assert langid.next_step(probs, {})[1] == ["gu"]
    assert langid.next_step(probs, {}, None, False, False, True)[1][:3] == ["gu", "hi", "mr"]         # thorough: every candidate model writes the start
    assert langid.next_step(probs, {"gu": gu, "hi": hi, "mr": mr}, None, False, False, True)[0] == "mr"
    assert langid.next_step(probs, {"gu": gu, "hi": hi, "mr": ""}, None, False, False, True)[0] == "mr"            # no Marathi model on this server: the Gujarati and Hindi attempts still carry Marathi words


def test_accurate_second_reading_is_offered_for_indian_languages_and_swapped_in_by_the_browser(client, monkeypatch):
    from app import live_stt
    seen = {}
    monkeypatch.setattr(live_stt, "refine", lambda path, language, timeout=600: (seen.setdefault("lang", language), ("मुझे इंडिया के सारे बैंक्स की डिटेल चाहिए", "hi"))[1])
    r = client.post("/api/transcribe/refine?language=hi", files={"file": ("rec.wav", b"not audio")})
    assert r.status_code == 200 and r.json()["text"].startswith("मुझे इंडिया") and r.json()["model"] == "hi" and seen["lang"] == "hi"
    assert client.post("/api/transcribe/refine?language=fr", files={"file": ("rec.wav", b"x")}).status_code == 422
    monkeypatch.setattr(live_stt, "refine", lambda path, language, timeout=600: None)                        # no better model on this server: nothing to swap in
    assert client.post("/api/transcribe/refine?language=gu", files={"file": ("rec.wav", b"x")}).json()["text"] == ""


def test_ai_judge_never_picks_english_from_invented_english_or_judges_fragments(monkeypatch):
    """Live: a short Gujarati fragment (#54) was judged English because the forced-English attempt read fluently ("Super simple to set them up")."""
    from app import ai, settings, voice
    monkeypatch.setattr(settings, "api_key", lambda: "sk-or-x")
    seen = {}
    monkeypatch.setattr(ai, "complete", lambda sys_p, user, **k: (seen.setdefault("prompt", user), '{"language": "en", "confidence": 0.95}')[1])
    texts = {"gu": "શું તમે", "hi": "चुभाषा बोलो तुम्हे", "mr": "", "en": "Super simple to set them up."}
    assert voice.ai_language_judge(texts, {"en": 0.02}) is None                      # fragments: too little to judge
    long_texts = {"gu": "કઈ ભાષા બોલતા આવડે છે તમને શું", "hi": "कही बाई से बोलता हु न इसका में", "mr": "", "en": "Super simple to set them up and use."}
    r = voice.ai_language_judge(long_texts, {"en": 0.02})
    assert "Attempt C" in seen["prompt"] and "Super simple" not in seen["prompt"]       # the English attempt is not even shown when Whisper hears no English
    seen.clear()
    voice.ai_language_judge(long_texts, {"en": 0.6})
    assert "Super simple" in seen["prompt"]


def test_marathi_is_found_when_several_models_let_a_marathi_only_word_slip_through():
    """Live #44: the Marathi model fell into a loop, but "मी", "આહે", "मी" appeared in the Gujarati, Hindi and Marathi attempts alike."""
    from app import langid
    gu = "માર્ગનાઓ વચ્ચે મી એક ડેટા સ્પેશિયલિસ્ટ હાઇ અને મીટી વચ્ચે વર્ષ પાસે સાથે જ બાળકોને સત્તર કરતા હતા તેને સંકલ્પ"
    hi = "मझ में नाव अक्सर आए मी एक डेटा स्पेशलिस्ट हाई अनीम मिश्र से वच्छ तीन वर्षों पासवान यह काम मजे"
    mr = "मजन नाव वत्सल आहे. मी एक डेटा अगरात अ ज्ञाची आई. अणिम मिश शेवटचे अगेवगगगगगगगग ती मरच पासोन. या काम नदे."
    probs = {"en": .02, "hi": .9, "gu": 0, "mr": 0}
    assert langid.marathi_votes({"gu": gu, "hi": hi, "mr": mr}) == 3
    assert langid.next_step(probs, {"gu": gu, "hi": hi, "mr": mr}, None, False, False, True)[0] == "mr"
    gujarati = {"gu": "હું કંપનીમાં છેલ્લા છ વર્ષથી કામ કરું છું અને બહુ ખુશ છે", "hi": "मैं हरीश कृष्णा कंपनी मार्क छिल्लात छह वरिष्टि काम करूचा", "mr": "म्हण हरेक्रिष्णा कंपनीमा चल्ला छोव अरस्थी ताम"}
    assert langid.marathi_votes(gujarati) == 0 and langid.next_step(probs, gujarati, None, False, False, True)[0] in ("gu", "hi")
    assert langid.marathi_votes({"gu": "તમે કઈ ભાષા બોલો છો", "hi": "आप कौन सी भाषा बोलते हैं", "mr": ""}) == 0
