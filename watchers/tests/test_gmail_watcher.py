from pathlib import Path

from ai_watchers.gmail_watcher import GmailWatcher, email_to_body


def test_disabled_without_token(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("GMAIL_TOKEN_PATH", str(tmp_path / "missing_token.json"))
    (tmp_path / "Needs_Action").mkdir()
    w = GmailWatcher(tmp_path, tmp_path / "state")
    assert w.enabled is False
    assert w.check_once() == []          # dormant, never raises


def test_email_to_body_renders_headers():
    body = email_to_body(
        from_="Client <c@example.com>", subject="Invoice please",
        snippet="Hi, can you send the July invoice?",
    )
    assert "Client <c@example.com>" in body
    assert "Invoice please" in body
    assert "## Suggested Actions" in body
