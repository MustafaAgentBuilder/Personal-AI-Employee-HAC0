from pathlib import Path

from ai_watchers.inbox_watcher import InboxWatcher


def make_vault(tmp_path: Path) -> Path:
    for d in ("Inbox", "Needs_Action"):
        (tmp_path / d).mkdir()
    return tmp_path


def test_new_pdf_creates_action_item(tmp_path: Path):
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "invoice.pdf").write_bytes(b"%PDF-fake")
    w = InboxWatcher(vault, tmp_path / "state")

    created = w.check_once()

    assert len(created) == 1
    content = created[0].read_text()
    assert "type: file_drop" in content
    assert "invoice.pdf" in content
    assert created[0].parent == vault / "Needs_Action"


def test_second_pass_is_idempotent(tmp_path: Path):
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "photo.png").write_bytes(b"x")
    w = InboxWatcher(vault, tmp_path / "state")
    assert len(w.check_once()) == 1
    assert w.check_once() == []          # same file, not re-reported


def test_md_and_csv_are_ignored(tmp_path: Path):
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "note.md").write_text("just a note")
    (vault / "Inbox" / "bank.csv").write_text("Date,Description,Amount")
    w = InboxWatcher(vault, tmp_path / "state")
    assert w.check_once() == []          # .md is human's, .csv is finance_watcher's
