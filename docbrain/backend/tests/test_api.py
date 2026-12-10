import json
import wave

import pytest
from fastapi.testclient import TestClient

from app import main, store


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB", str(tmp_path / "t.db"))
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setenv("DOCBRAIN_SETTINGS", str(tmp_path / "s.json"))
    return TestClient(main.app)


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
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    class R:
        def raise_for_status(self): pass
        def json(self): return {"choices": [{"message": {"content": "It is lapis."}}]}
    monkeypatch.setattr(ai.httpx, "post", lambda *a, **k: R())
    assert client.post("/api/ask", json={"question": "lapis"}).json()["answer"] == "It is lapis."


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
    assert r["ai_summary"] is None
    assert client.get("/api/documents/999/insights").status_code == 404


def test_settings_key_roundtrip(client, tmp_path):
    assert client.get("/api/settings").json()["has_key"] is False
    r = client.put("/api/settings", json={"openrouter_key": "sk-or-secret1234", "model": "x/y"}).json()
    assert r == {"has_key": True, "key_hint": "...1234", "model": "x/y"}
    assert "secret" not in client.get("/api/settings").text
    client.put("/api/settings", json={"openrouter_key": ""})
    assert client.get("/api/settings").json()["has_key"] is False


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


def test_bad_token_does_not_break_insights_or_ask(client, tmp_path, monkeypatch):
    import httpx
    from app import ai
    p = tmp_path / "n.csv"; p.write_text("a,b\nlapis,3\n"); d = up(client, p).json()
    monkeypatch.setenv("OPENROUTER_API_KEY", "bad")
    def deny(*a, **k):
        raise httpx.HTTPStatusError("x", request=httpx.Request("POST", "http://x"), response=httpx.Response(401))
    monkeypatch.setattr(ai.httpx, "post", deny)
    r = client.get(f"/api/documents/{d['id']}/insights")
    assert r.status_code == 200 and "rejected the token" in r.json()["ai_error"]
    a = client.post("/api/ask", json={"question": "lapis"})
    assert a.status_code == 502 and "rejected the token" in a.json()["detail"]
