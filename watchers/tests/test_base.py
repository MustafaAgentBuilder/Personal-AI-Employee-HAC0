from pathlib import Path

from ai_watchers.base import BaseWatcher, SeenStore


def test_seen_store_roundtrip(tmp_path: Path):
    store = SeenStore(tmp_path / "seen.json")
    assert not store.is_seen("abc")
    store.mark("abc")
    assert store.is_seen("abc")
    # persists across instances
    assert SeenStore(tmp_path / "seen.json").is_seen("abc")


class TickWatcher(BaseWatcher):
    def __init__(self, vault, state_dir):
        super().__init__(vault, state_dir)
        self.ticks = 0

    def check_once(self):
        self.ticks += 1
        return []


def test_base_watcher_check_once_counts(tmp_path: Path):
    w = TickWatcher(tmp_path, tmp_path / "state")
    assert w.check_once() == []
    assert w.ticks == 1
