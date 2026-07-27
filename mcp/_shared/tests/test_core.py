import json
from pathlib import Path

from vaultio.core import (
    atomic_write,
    audit,
    count_recent_actions,
    env,
    repo_root,
)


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
