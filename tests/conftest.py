import sys

import pytest


@pytest.fixture(autouse=True)
def no_real_whisper(monkeypatch):
    """Keep unit tests hermetic: force the .txt sidecar path even if Whisper is installed."""
    monkeypatch.setitem(sys.modules, "faster_whisper", None)
