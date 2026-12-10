import wave

from voice_insights import workflow


def test_offline_pipeline(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    wav = tmp_path / "memo.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes(b"\0\0" * 16000)
    (tmp_path / "memo.txt").write_text("Shipment to Dubai is delayed. We need to call the supplier today.")
    r = workflow.run(str(wav))
    assert r["backend"] == "rules"
    assert any("call the supplier" in a for a in r["action_items"])


def _wav(tmp_path, text):
    wav = tmp_path / "a.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes(b"\0\0" * 1600)
    (tmp_path / "a.txt").write_text(text)
    return str(wav)


def test_llm_used_and_fenced_json_parsed(tmp_path, monkeypatch):
    import sys, types
    reply = types.SimpleNamespace(content=[types.SimpleNamespace(
        text='```json\n{"summary":"s","keywords":["k"],"action_items":[]}\n```')])
    fake = types.SimpleNamespace(Anthropic=lambda: types.SimpleNamespace(
        messages=types.SimpleNamespace(create=lambda **kw: reply)))
    monkeypatch.setitem(sys.modules, "anthropic", fake)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    assert workflow.run(_wav(tmp_path, "hello"))["backend"] == "claude"


def test_llm_failure_falls_back(tmp_path, monkeypatch):
    import sys, types
    def boom(**kw): raise RuntimeError("down")
    fake = types.SimpleNamespace(Anthropic=lambda: types.SimpleNamespace(
        messages=types.SimpleNamespace(create=boom)))
    monkeypatch.setitem(sys.modules, "anthropic", fake)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    assert workflow.run(_wav(tmp_path, "We must ship today."))["backend"] == "rules"


def test_cli(tmp_path, monkeypatch, capsys):
    from voice_insights.__main__ import main
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert main([_wav(tmp_path, "Please send the invoice.")]) == 0
    assert "invoice" in capsys.readouterr().out


def test_ollama_backend(tmp_path, monkeypatch):
    import io, urllib.request
    resp = io.BytesIO(b'{"response": "{\\"summary\\":\\"s\\",\\"keywords\\":[],\\"action_items\\":[]}"}')
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: resp)
    monkeypatch.setenv("USE_OLLAMA", "1")
    assert workflow.run(_wav(tmp_path, "hi"))["backend"] == "ollama"
