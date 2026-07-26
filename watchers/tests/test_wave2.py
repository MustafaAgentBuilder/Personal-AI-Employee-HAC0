"""W2-2 (self-activation, settling, content keys) and W2-3 (CRLF, TZ, junk, case)."""
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest

from ai_watchers.base import BaseWatcher, SeenStore
from ai_watchers.finance_watcher import FinanceWatcher
from ai_watchers.gmail_watcher import GmailWatcher
from ai_watchers.inbox_watcher import InboxWatcher
from ai_watchers.schema import action_filename, configured_tz

CSV = ("Date,Description,Amount\n"
       "2026-07-20,Client payment,450.00\n"
       "2026-07-21,Spotify,-9.99\n")
TABLE = ("| Date | Description | Amount | Category | Flag |\n"
         "|---|---|---|---|---|\n")


def make_vault(tmp_path: Path, newline: str = "\n") -> Path:
    for d in ("Inbox", "Needs_Action", "Accounting"):
        (tmp_path / d).mkdir()
    body = ("# Ledger\n\n" + TABLE + "\n*Rows appear above.*\n")
    (tmp_path / "Accounting" / "Current_Month.md").write_bytes(
        body.replace("\n", newline).encode("utf-8"))
    return tmp_path


# ── D11: self-activation, no restart required ───────────────────────────────

def test_gmail_activates_when_the_token_appears_mid_run(tmp_path: Path, monkeypatch):
    """The plan promises 'activates itself the moment credentials appear'.
    `enabled` was a constructor snapshot, so it took a restart."""
    token = tmp_path / "token.json"
    monkeypatch.setenv("GMAIL_TOKEN_PATH", str(token))
    (tmp_path / "Needs_Action").mkdir()
    w = GmailWatcher(tmp_path, tmp_path / "state")
    assert w.enabled is False

    token.write_text('{"token": "fake"}')      # gmail_auth just finished

    assert w.enabled is True, "still dormant until restart"


def test_gmail_deactivates_if_the_token_is_removed(tmp_path: Path, monkeypatch):
    token = tmp_path / "token.json"
    token.write_text("{}")
    monkeypatch.setenv("GMAIL_TOKEN_PATH", str(token))
    (tmp_path / "Needs_Action").mkdir()
    w = GmailWatcher(tmp_path, tmp_path / "state")
    assert w.enabled is True

    token.unlink()

    assert w.enabled is False


def test_deleting_the_state_file_mid_run_is_respected(tmp_path: Path):
    """`mark()` rewrote the whole in-memory set, silently undoing the deletion."""
    store = SeenStore(tmp_path / "seen.json")
    store.mark("old-1")
    store.mark("old-2")

    store.path.unlink()                        # human clears it in Explorer
    store.mark("new-1")

    on_disk = json.loads(store.path.read_text(encoding="utf-8"))
    assert on_disk == ["new-1"], f"resurrected deleted keys: {on_disk}"


def test_externally_added_keys_are_not_lost(tmp_path: Path):
    store = SeenStore(tmp_path / "seen.json")
    store.mark("a")
    store.path.write_text(json.dumps(["a", "b"]), encoding="utf-8")

    store.mark("c")

    assert set(json.loads(store.path.read_text(encoding="utf-8"))) == {"a", "b", "c"}


# ── D12: settle before claiming ─────────────────────────────────────────────

def test_file_still_being_written_is_not_claimed(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(BaseWatcher, "SETTLE_SECONDS", 30.0)
    vault = make_vault(tmp_path)
    big = vault / "Inbox" / "scan.pdf"
    big.write_bytes(b"partial")                # copy in flight, mtime = now
    w = InboxWatcher(vault, tmp_path / "state")

    assert w.check_once() == [], "claimed a file that was still copying"


def test_file_is_claimed_once_it_stops_changing(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(BaseWatcher, "SETTLE_SECONDS", 30.0)
    vault = make_vault(tmp_path)
    f = vault / "Inbox" / "scan.pdf"
    f.write_bytes(b"partial")
    w = InboxWatcher(vault, tmp_path / "state")
    w.check_once()                             # first observation

    created = w.check_once()                   # unchanged since → settled

    assert len(created) == 1


def test_a_file_that_grew_between_polls_is_not_claimed(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(BaseWatcher, "SETTLE_SECONDS", 30.0)
    vault = make_vault(tmp_path)
    f = vault / "Inbox" / "scan.pdf"
    f.write_bytes(b"a")
    w = InboxWatcher(vault, tmp_path / "state")
    w.check_once()
    f.write_bytes(b"aa" * 100)                 # still copying

    assert w.check_once() == []


def test_settled_file_reports_its_full_size(tmp_path: Path):
    """The old code stat()'d the instant the file appeared: 40 MB read as 7 bytes."""
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "scan.pdf").write_bytes(b"x" * 4096)

    created = InboxWatcher(vault, tmp_path / "state").check_once()

    assert "4096 bytes" in created[0].read_text(encoding="utf-8")


def test_old_file_is_settled_without_a_second_poll(tmp_path: Path, monkeypatch):
    """--once must still work: a file that finished copying a while ago is settled."""
    monkeypatch.setattr(BaseWatcher, "SETTLE_SECONDS", 2.0)
    vault = make_vault(tmp_path)
    f = vault / "Inbox" / "old.pdf"
    f.write_bytes(b"done long ago")
    old = time.time() - 600
    os.utime(f, (old, old))

    assert len(InboxWatcher(vault, tmp_path / "state").check_once()) == 1


# ── C1: InboxWatcher on content identity ────────────────────────────────────

def test_inbox_reuses_a_filename_with_new_content(tmp_path: Path):
    vault = make_vault(tmp_path)
    f = vault / "Inbox" / "scan.pdf"
    f.write_bytes(b"first scan")
    w = InboxWatcher(vault, tmp_path / "state")
    w.check_once()

    f.write_bytes(b"a completely different second scan")

    assert len(w.check_once()) == 1, "new content under an old name went unseen"


def test_inbox_ignores_an_identical_copy(tmp_path: Path):
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "scan.pdf").write_bytes(b"same bytes")
    w = InboxWatcher(vault, tmp_path / "state")
    w.check_once()
    (vault / "Inbox" / "scan (1).pdf").write_bytes(b"same bytes")

    assert w.check_once() == []


# ── W2-3: junk files, case sensitivity, CRLF, TZ ────────────────────────────

@pytest.mark.parametrize("junk", [
    "Thumbs.db", "desktop.ini", ".DS_Store", "~$budget.docx",
    "installer.exe.crdownload", "report.pdf.part",
])
def test_os_and_browser_junk_is_ignored(tmp_path: Path, junk):
    vault = make_vault(tmp_path)
    (vault / "Inbox" / junk).write_bytes(b"noise")

    assert InboxWatcher(vault, tmp_path / "state").check_once() == []


def test_chrome_download_produces_one_item_not_two(tmp_path: Path):
    vault = make_vault(tmp_path)
    w = InboxWatcher(vault, tmp_path / "state")
    part = vault / "Inbox" / "invoice.pdf.crdownload"
    part.write_bytes(b"downloading")
    w.check_once()

    part.rename(vault / "Inbox" / "invoice.pdf")   # download completes

    created = w.check_once()
    assert len(created) == 1
    assert "invoice.pdf" in created[0].read_text(encoding="utf-8")


def test_uppercase_csv_is_processed(tmp_path: Path):
    """glob('*.csv') is case-insensitive on Windows but not on the Linux VM."""
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "BANK.CSV").write_text(CSV)

    created = FinanceWatcher(vault, tmp_path / "state",
                             flag_threshold=100.0).check_once()

    assert len(created) == 1
    assert "Client payment" in (vault / "Accounting" / "Current_Month.md").read_text(
        encoding="utf-8")


def test_uppercase_csv_is_not_also_a_file_drop(tmp_path: Path):
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "BANK.CSV").write_text(CSV)

    assert InboxWatcher(vault, tmp_path / "state").check_once() == []


def test_crlf_ledger_keeps_its_line_endings(tmp_path: Path):
    vault = make_vault(tmp_path, newline="\r\n")
    (vault / "Inbox" / "bank.csv").write_text(CSV)

    FinanceWatcher(vault, tmp_path / "state", flag_threshold=100.0).check_once()

    raw = (vault / "Accounting" / "Current_Month.md").read_bytes()
    assert b"\r\n" in raw
    assert raw.replace(b"\r\n", b"") .count(b"\n") == 0, "mixed line endings"


def test_lf_ledger_stays_lf(tmp_path: Path):
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "bank.csv").write_text(CSV)

    FinanceWatcher(vault, tmp_path / "state", flag_threshold=100.0).check_once()

    assert b"\r\n" not in (vault / "Accounting" / "Current_Month.md").read_bytes()


# ── D13: TZ-aware filenames ─────────────────────────────────────────────────

def test_filename_date_uses_the_configured_tz_not_utc():
    """23:30 UTC is already the next day in Asia/Karachi (+05:00). Filing the
    item under the UTC date puts it under 'yesterday' for Mustafa."""
    late = datetime(2026, 7, 26, 23, 30, tzinfo=UTC)

    name = action_filename("email", "abc", when=late)

    assert name.endswith("_2026-07-27.md"), name


def test_filename_date_matches_local_today():
    today = datetime.now(UTC).astimezone(configured_tz()).date().isoformat()
    assert action_filename("file_drop", "x").endswith(f"_{today}.md")


def test_received_timestamp_stays_utc():
    from ai_watchers.schema import needs_action_markdown
    md = needs_action_markdown(item_type="manual", source="user", body="x")
    received = next(ln for ln in md.splitlines() if ln.startswith("received:"))
    assert received.rstrip().endswith("+00:00"), received


def test_system_type_is_valid_for_machine_health():
    from ai_watchers.schema import needs_action_markdown
    md = needs_action_markdown(item_type="system", source="finance_watcher",
                               body="state file corrupt", priority="high")
    assert "type: system" in md


def test_corrupt_state_alert_uses_the_system_type(tmp_path: Path):
    vault = make_vault(tmp_path)
    state = tmp_path / "state" / "finance_seen.json"
    state.parent.mkdir(parents=True)
    state.write_text("{ not json")

    FinanceWatcher(vault, tmp_path / "state", flag_threshold=100.0)

    alerts = list((vault / "Needs_Action").glob("SYSTEM_*.md"))
    assert len(alerts) == 1
    assert "type: system" in alerts[0].read_text(encoding="utf-8")
