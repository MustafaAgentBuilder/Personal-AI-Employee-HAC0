import json
from pathlib import Path

import pytest

from email_mcp import actions, cli

APPROVAL = """---
type: approval_request
action: send_email
created: 2026-07-26T10:00:00Z
expires: 2099-01-01T00:00:00Z
plan_ref: PLAN_x.md
status: pending
to: client@example.com
subject: January invoice
---

Body text that becomes the email body.
"""


@pytest.fixture()
def vault(tmp_path: Path, monkeypatch):
    (tmp_path / "Logs").mkdir()
    monkeypatch.setenv("VAULT_PATH", str(tmp_path))
    monkeypatch.setenv("DRY_RUN", "true")
    monkeypatch.setenv("MAX_EMAILS_PER_HOUR", "10")
    return tmp_path


def _warrant(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "SEND_EMAIL_client_2026-07-26.md"
    path.write_text(text, encoding="utf-8")
    return path


def _run(path: Path, capsys) -> tuple[int, dict]:
    code = cli.main(["execute", "--approval-file", str(path)])
    out = capsys.readouterr().out.strip()
    return code, json.loads(out)


def test_happy_path_executes_warrant(vault, tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("DRY_RUN", "false")
    monkeypatch.setattr(actions, "_gmail_send", lambda raw: {"id": "msg-1"})

    code, result = _run(_warrant(tmp_path, APPROVAL), capsys)

    assert code == 0
    assert result["status"] == "sent"
    assert result["message_id"] == "msg-1"
    log = next((vault / "Logs").glob("*.json"))
    entry = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
    assert entry["target"] == "client@example.com"
    assert entry["approval_status"] == "approved"   # the warrant proves HITL
    assert entry["approved_by"] == "human"


def test_dry_run_warrant_is_exit_zero(vault, tmp_path, capsys):
    code, result = _run(_warrant(tmp_path, APPROVAL), capsys)
    assert code == 0
    assert result["status"] == "dry_run"


def test_bom_prefixed_warrant_still_executes(vault, tmp_path, capsys, monkeypatch):
    """The seam, not the parser: `test_a_byte_order_mark_does_not_void_the_warrant`
    in mcp/_shared covers the function, but only this catches cli.py drifting back
    to a private BOM-blind copy — which is the exact shape of the live bug, an
    executor that accepted a file this door then refused with `type=None`."""
    monkeypatch.setenv("DRY_RUN", "false")
    monkeypatch.setattr(actions, "_gmail_send", lambda raw: {"id": "msg-bom"})

    code, result = _run(_warrant(tmp_path, "\ufeff" + APPROVAL), capsys)

    assert code == 0
    assert result["status"] == "sent"


def test_expired_warrant_is_refused(vault, tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("DRY_RUN", "false")
    monkeypatch.setattr(actions, "_gmail_send",
                        lambda raw: pytest.fail("expired warrant reached the network"))

    expired = APPROVAL.replace("2099-01-01T00:00:00Z", "2020-01-01T00:00:00Z")
    code, result = _run(_warrant(tmp_path, expired), capsys)

    assert code == 2
    assert result["status"] == "refused"
    assert "expire" in result["reason"].lower()


def test_missing_required_field_is_refused(vault, tmp_path, capsys):
    for missing in ("to: client@example.com\n", "subject: January invoice\n"):
        code, result = _run(_warrant(tmp_path, APPROVAL.replace(missing, "")), capsys)
        assert code == 2
        assert result["status"] == "refused"


def test_wrong_action_is_refused(vault, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(actions, "_gmail_send",
                        lambda raw: pytest.fail("wrong action reached the network"))
    wrong = APPROVAL.replace("action: send_email", "action: payment")
    code, result = _run(_warrant(tmp_path, wrong), capsys)
    assert code == 2
    assert "action" in result["reason"].lower()


def test_wrong_type_is_refused(vault, tmp_path, capsys):
    wrong = APPROVAL.replace("type: approval_request", "type: email")
    code, _ = _run(_warrant(tmp_path, wrong), capsys)
    assert code == 2


def test_missing_file_is_refused_not_crash(vault, tmp_path, capsys):
    code, result = _run(tmp_path / "nope.md", capsys)
    assert code == 2
    assert result["status"] == "refused"


def test_body_becomes_the_email_body(vault, tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("DRY_RUN", "false")
    captured = {}

    def _capture(raw):
        captured["raw"] = raw
        return {"id": "msg-2"}

    monkeypatch.setattr(actions, "_gmail_send", _capture)
    _run(_warrant(tmp_path, APPROVAL), capsys)

    import base64
    decoded = base64.urlsafe_b64decode(captured["raw"]).decode()
    assert "Body text that becomes the email body." in decoded
    assert "January invoice" in decoded


def test_transport_failure_is_exit_one(vault, tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("DRY_RUN", "false")

    def _fail(raw):
        raise RuntimeError("gmail 503")

    monkeypatch.setattr(actions, "_gmail_send", _fail)
    code, result = _run(_warrant(tmp_path, APPROVAL), capsys)

    assert code == 1
    assert result["status"] == "failed"
    assert "gmail 503" in result["reason"]
