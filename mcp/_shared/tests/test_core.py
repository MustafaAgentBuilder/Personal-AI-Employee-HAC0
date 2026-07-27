import json
from pathlib import Path

import vaultio.core
from vaultio.core import (
    atomic_write,
    audit,
    count_recent_actions,
    env,
    local_now,
    parse_frontmatter,
    repo_root,
)

WARRANT = """---
type: approval_request
action: send_email
to: client@example.com
---

Body text that becomes the email body.
"""


def test_repo_root_has_constitution():
    assert (repo_root() / "CLAUDE.md").exists()


def test_blank_env_is_treated_as_absent(monkeypatch):
    monkeypatch.setenv("SOME_PATH", "")
    assert env("SOME_PATH", "fallback") == "fallback"      # blank != set
    monkeypatch.setenv("SOME_PATH", "real")
    assert env("SOME_PATH", "fallback") == "real"


def test_atomic_write_leaves_no_tmp_and_replaces(tmp_path: Path):
    target = tmp_path / "ledger.md"
    atomic_write(target, "first")
    atomic_write(target, "second")
    assert target.read_text(encoding="utf-8") == "second"
    assert list(tmp_path.glob("*.tmp")) == []


def test_audit_appends_one_valid_json_line(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("VAULT_PATH", str(tmp_path))
    (tmp_path / "Logs").mkdir()
    audit("email_send", "client@example.com", {"subject": "hi"},
          approval_status="approved", approved_by="human",
          dry_run=False, result="success")
    logs = list((tmp_path / "Logs").glob("*.json"))
    assert len(logs) == 1
    lines = [line for line in logs[0].read_text(encoding="utf-8").splitlines()
             if line.strip()]
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["action_type"] == "email_send"
    assert entry["approved_by"] == "human"
    assert entry["dry_run"] is False
    assert set(entry) == {
        "timestamp", "action_type", "actor", "target", "parameters",
        "approval_status", "approved_by", "dry_run", "result", "error",
    }


def test_audit_is_append_only(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("VAULT_PATH", str(tmp_path))
    (tmp_path / "Logs").mkdir()
    audit("a", "t1")
    audit("b", "t2")
    log = next((tmp_path / "Logs").glob("*.json"))
    lines = [line for line in log.read_text(encoding="utf-8").splitlines()
             if line.strip()]
    assert [json.loads(line)["action_type"] for line in lines] == ["a", "b"]


def test_count_recent_actions_windows_correctly(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("VAULT_PATH", str(tmp_path))
    (tmp_path / "Logs").mkdir()
    for _ in range(3):
        audit("email_send", "x@example.com", dry_run=False)
    audit("dashboard_updated", "Dashboard.md", dry_run=False)
    assert count_recent_actions("email_send", 3600) == 3
    assert count_recent_actions("email_send", 0) == 0     # zero-width window


def test_dry_runs_do_not_consume_rate_limit_quota(tmp_path: Path, monkeypatch):
    """S0 ruling v1.6.0: the limit counts emails that actually left the machine.
    Before this, ten dry-run rehearsals locked out real sends for an hour."""
    monkeypatch.setenv("VAULT_PATH", str(tmp_path))
    (tmp_path / "Logs").mkdir()
    for _ in range(5):
        audit("email_send", "x@example.com", dry_run=True)
    assert count_recent_actions("email_send", 3600) == 0

    audit("email_send", "x@example.com", dry_run=False)
    assert count_recent_actions("email_send", 3600) == 1


def test_failed_and_refused_actions_do_not_consume_quota(tmp_path: Path, monkeypatch):
    """A send that never landed must not eat the quota of one that could."""
    monkeypatch.setenv("VAULT_PATH", str(tmp_path))
    (tmp_path / "Logs").mkdir()
    audit("email_send", "x@example.com", dry_run=False, result="failure",
          error="gmail 503")
    assert count_recent_actions("email_send", 3600) == 0


def test_parse_frontmatter_splits_fields_from_body():
    fields, body = parse_frontmatter(WARRANT)
    assert fields["type"] == "approval_request"
    assert fields["to"] == "client@example.com"
    assert body == "Body text that becomes the email body."


def test_a_byte_order_mark_does_not_void_the_warrant():
    """Carried from orchestrator/tests (REQ_S4_vaultio_shared_helpers §1b). Found
    live, not imagined: the first end-to-end run rejected a valid warrant for
    `type=None` because the file began with U+FEFF, so `---` != `---`. Windows
    editors and PowerShell 5.1's `-Encoding utf8` both write that BOM. Fail-closed,
    but for a reason no human would ever guess from the rejection message."""
    fields, body = parse_frontmatter("\ufeff" + WARRANT)
    assert fields["type"] == "approval_request"
    assert body == "Body text that becomes the email body."


def test_unterminated_frontmatter_is_not_a_warrant():
    """Half a warrant is not a mandate: no closing `---` means no fields at all,
    so a truncated file cannot authorise the fields it happens to contain."""
    fields, _ = parse_frontmatter("---\ntype: approval_request\nto: x@example.com\n")
    assert fields == {}


def test_local_now_keeps_its_private_alias():
    """S4 imports `_local_now` until it switches; the alias is the promise."""
    assert vaultio.core._local_now is local_now
