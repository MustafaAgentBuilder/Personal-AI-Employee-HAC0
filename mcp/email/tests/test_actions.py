import json
from pathlib import Path

import pytest

from email_mcp import actions


@pytest.fixture()
def vault(tmp_path: Path, monkeypatch):
    (tmp_path / "Logs").mkdir()
    monkeypatch.setenv("VAULT_PATH", str(tmp_path))
    monkeypatch.setenv("DRY_RUN", "true")
    monkeypatch.setenv("MAX_EMAILS_PER_HOUR", "10")
    return tmp_path


def _log_lines(vault: Path) -> list[dict]:
    log = next((vault / "Logs").glob("*.json"))
    return [json.loads(line)
            for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_dry_run_does_not_send_and_says_so(vault, monkeypatch):
    called = False

    def _boom(*a, **k):
        nonlocal called
        called = True
        raise AssertionError("network touched during DRY_RUN")

    monkeypatch.setattr(actions, "_gmail_send", _boom)

    result = actions.send_email(to="client@example.com", subject="Hi", body="Body")

    assert result["status"] == "dry_run"
    assert result["dry_run"] is True
    assert called is False
    entry = _log_lines(vault)[-1]
    assert entry["action_type"] == "email_send"
    assert entry["dry_run"] is True
    assert entry["target"] == "client@example.com"


def test_real_send_calls_gmail_and_logs_not_dry(vault, monkeypatch):
    monkeypatch.setenv("DRY_RUN", "false")
    monkeypatch.setattr(actions, "_gmail_send", lambda raw: {"id": "msg-123"})

    result = actions.send_email(to="client@example.com", subject="Hi", body="Body")

    assert result["status"] == "sent"
    assert result["message_id"] == "msg-123"
    entry = _log_lines(vault)[-1]
    assert entry["dry_run"] is False
    assert entry["result"] == "success"


def test_rate_limit_refuses_and_logs_refusal(vault, monkeypatch):
    monkeypatch.setenv("DRY_RUN", "false")
    monkeypatch.setenv("MAX_EMAILS_PER_HOUR", "2")
    monkeypatch.setattr(actions, "_gmail_send", lambda raw: {"id": "ok"})

    actions.send_email(to="a@example.com", subject="1", body="b")
    actions.send_email(to="b@example.com", subject="2", body="b")
    third = actions.send_email(to="c@example.com", subject="3", body="b")

    assert third["status"] == "refused"
    assert "rate limit" in third["reason"].lower()
    entry = _log_lines(vault)[-1]
    assert entry["result"] == "failure"       # a refusal is not a success
    assert entry["error"]


def test_failure_is_logged_then_raised(vault, monkeypatch):
    monkeypatch.setenv("DRY_RUN", "false")

    def _fail(raw):
        raise RuntimeError("gmail 503")

    monkeypatch.setattr(actions, "_gmail_send", _fail)

    with pytest.raises(RuntimeError):
        actions.send_email(to="x@example.com", subject="s", body="b")

    entry = _log_lines(vault)[-1]
    assert entry["result"] == "failure"
    assert "gmail 503" in entry["error"]


def test_rejects_obviously_invalid_recipient(vault):
    result = actions.send_email(to="not-an-email", subject="s", body="b")
    assert result["status"] == "refused"


def test_attachment_missing_is_refused_not_silently_dropped(vault):
    result = actions.send_email(to="a@example.com", subject="s", body="b",
                                attachment_path="does/not/exist.pdf")
    assert result["status"] == "refused"
    assert "attachment" in result["reason"].lower()
