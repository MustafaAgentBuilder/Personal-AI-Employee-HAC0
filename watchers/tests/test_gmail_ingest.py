"""The credentialed Gmail path — the one the whole Silver gate runs through,
and the one that had zero coverage. D9 (pagination) lives here.
"""
from pathlib import Path

import pytest

from ai_watchers.gmail_watcher import GmailWatcher

from .fake_gmail import FakeGmail, message


@pytest.fixture
def vault(tmp_path: Path) -> Path:
    (tmp_path / "Needs_Action").mkdir()
    return tmp_path


def watcher(vault: Path, msgs) -> GmailWatcher:
    return GmailWatcher(vault, vault / "state", service=FakeGmail(msgs))


def test_injected_service_makes_the_watcher_live(vault: Path):
    w = watcher(vault, [message("a1")])
    assert w.enabled is True


def test_three_unread_become_three_items(vault: Path):
    w = watcher(vault, [message("a1", subject="Invoice please"),
                        message("a2"), message("a3")])

    created = w.check_once()

    assert len(created) == 3
    assert len(list((vault / "Needs_Action").glob("EMAIL_*.md"))) == 3
    body = created[0].read_text(encoding="utf-8")
    assert "type: email" in body
    assert "Invoice please" in body
    assert "gmail_id: a1" in body


def test_already_seen_message_is_skipped(vault: Path):
    w = watcher(vault, [message("a1"), message("a2")])
    assert len(w.check_once()) == 2
    assert w.check_once() == []


def test_missing_headers_still_produce_an_item(vault: Path):
    """A payload without the requested headers must not raise (review nit 9)."""
    w = watcher(vault, [message("a1", headers=[])])

    created = w.check_once()

    assert len(created) == 1
    body = created[0].read_text(encoding="utf-8")
    assert "(no subject)" in body


def test_missing_payload_key_still_produces_an_item(vault: Path):
    msgs = [{"id": "a1", "full": {"snippet": "no payload at all"}}]
    w = watcher(vault, msgs)

    created = w.check_once()

    assert len(created) == 1
    assert "no payload at all" in created[0].read_text(encoding="utf-8")


# ── D9: pagination ──────────────────────────────────────────────────────────

def test_backlog_larger_than_one_page_is_fully_ingested(vault: Path, monkeypatch):
    """25 unread with a page size of 10 must yield 25 items. Before the fix the
    watcher read page 1 forever and the other 15 were never seen."""
    monkeypatch.setattr(GmailWatcher, "PAGE_SIZE", 10)
    msgs = [message(f"m{i:02d}") for i in range(25)]
    w = watcher(vault, msgs)

    created = w.check_once()

    assert len(created) == 25, "backlog beyond the first page was dropped"
    assert len({p.name for p in created}) == 25
    assert w._service.list_calls == 3          # 10 + 10 + 5


def test_pagination_stops_at_the_cap_and_says_so(vault: Path, monkeypatch, caplog):
    """No silent caps: if we stop early the human must be told."""
    monkeypatch.setattr(GmailWatcher, "PAGE_SIZE", 10)
    monkeypatch.setattr(GmailWatcher, "MAX_PER_POLL", 20)
    w = watcher(vault, [message(f"m{i:02d}") for i in range(50)])

    created = w.check_once()

    assert len(created) == 20
    assert any("cap" in r.message.lower() for r in caplog.records)


def test_ids_are_not_marked_read_in_gmail(vault: Path):
    """Dedupe is ours; Mustafa's inbox is not ours to modify."""
    fake = FakeGmail([message("a1")])
    w = GmailWatcher(vault, vault / "state", service=fake)
    w.check_once()

    assert not hasattr(fake, "modify_calls")
    assert w.seen.is_seen("a1"), "dedupe must live in our own state store"
