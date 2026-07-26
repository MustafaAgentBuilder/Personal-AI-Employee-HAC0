import pytest

from ai_watchers.base import BaseWatcher


@pytest.fixture(autouse=True)
def _no_settle_delay(monkeypatch):
    """Tests write a file and poll in the same millisecond, so every file looks
    'just modified' and the settle check would skip it. Disable the age window
    by default; the tests that exercise settling set it explicitly."""
    monkeypatch.setattr(BaseWatcher, "SETTLE_SECONDS", 0.0)
