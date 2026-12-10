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
