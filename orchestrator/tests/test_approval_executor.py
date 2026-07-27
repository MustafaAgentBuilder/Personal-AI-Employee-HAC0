"""The executor is the one place where "a human approved this" becomes "this happened".

These tests are the specification. Adapted from specs/sessions/S4.md Task 2, with
three additions the plan did not cover but the contracts require: the ratified 0/2/1
exit-code taxonomy (mcp-tools.md), non-clobbering moves (vault-folders.md uniqueness),
and `plan_ref` path-traversal (the field is model-written text).
"""

import json
from pathlib import Path

import pytest

from aiemp_orchestrator import approval_executor as ex

APPROVAL = """---
type: approval_request
action: send_email
created: 2026-07-26T10:00:00Z
expires: {expires}
plan_ref: PLAN_demo.md
status: pending
to: client@example.com
subject: Demo
---

Body of the email.
"""


@pytest.fixture()
def vault(tmp_path: Path, monkeypatch):
    for d in ("Approved", "Rejected", "Done", "Needs_Action", "Logs",
              "In_Progress/executor", "Plans"):
        (tmp_path / d).mkdir(parents=True)
    monkeypatch.setenv("VAULT_PATH", str(tmp_path))
    monkeypatch.setenv("TZ", "UTC")
    return tmp_path


def _write_approval(vault: Path, name="EMAIL_demo.md", expires="2099-01-01T00:00:00Z",
                    body=APPROVAL):
    p = vault / "Approved" / name
    p.write_text(body.format(expires=expires), encoding="utf-8")
    return p


def _log_entries(vault: Path) -> list[dict]:
    logs = sorted((vault / "Logs").glob("*.json"))
    entries = []
    for log in logs:
        entries += [json.loads(line)
                    for line in log.read_text(encoding="utf-8").splitlines()
                    if line.strip()]
    return entries


def _escalated(vault: Path) -> Path:
    files = list((vault / "Needs_Action").glob("*.md"))
    assert len(files) == 1, f"expected exactly one escalation, got {files}"
    return files[0]


# ── the happy path ──────────────────────────────────────────────────────────

def test_success_moves_to_done_and_logs_human_approval(vault, monkeypatch):
    _write_approval(vault)
    (vault / "Plans" / "PLAN_demo.md").write_text("---\nstatus: draft\n---\n",
                                                  encoding="utf-8")
    monkeypatch.setattr(ex, "_run_cli", lambda pkg, path: (0, '{"status":"sent"}'))

    results = ex.scan_once()

    assert results[0]["status"] == "sent"
    assert (vault / "Done" / "EMAIL_demo.md").exists()
    assert (vault / "Done" / "PLAN_demo.md").exists()          # plan travels with it
    assert list((vault / "Approved").glob("*.md")) == []
    assert list((vault / "In_Progress" / "executor").glob("*.md")) == []

    entry = _log_entries(vault)[-1]
    assert entry["approval_status"] == "approved"
    assert entry["approved_by"] == "human"
    assert entry["result"] == "success"


def test_missing_plan_ref_is_not_fatal(vault, monkeypatch):
    _write_approval(vault)          # no PLAN_demo.md on disk
    monkeypatch.setattr(ex, "_run_cli", lambda pkg, path: (0, '{"status":"sent"}'))

    ex.scan_once()

    assert (vault / "Done" / "EMAIL_demo.md").exists()


# ── refusals: the warrant never reaches the CLI ─────────────────────────────

def test_expired_warrant_is_rejected_never_executed(vault, monkeypatch):
    _write_approval(vault, expires="2020-01-01T00:00:00Z")
    called = False

    def _never(pkg, path):
        nonlocal called
        called = True
        return (0, "{}")

    monkeypatch.setattr(ex, "_run_cli", _never)

    ex.scan_once()

    assert called is False
    assert (vault / "Rejected" / "EMAIL_demo.md").exists()
    assert _log_entries(vault)[-1]["result"] == "failure"


def test_unknown_action_is_rejected(vault, monkeypatch):
    _write_approval(vault, name="WEIRD.md",
                    body=APPROVAL.replace("action: send_email",
                                          "action: launch_missiles"))
    monkeypatch.setattr(ex, "_run_cli", lambda pkg, path: (0, "{}"))

    ex.scan_once()

    assert (vault / "Rejected" / "WEIRD.md").exists()


def test_payment_is_refused_loudly(vault, monkeypatch):
    """Constitution: payments stay DRY_RUN forever and have no MCP package. An
    approved payment warrant must die here, not find a hand to execute it."""
    _write_approval(vault, name="PAY.md",
                    body=APPROVAL.replace("action: send_email", "action: payment"))
    monkeypatch.setattr(ex, "_run_cli", lambda pkg, path: (0, "{}"))

    ex.scan_once()

    assert (vault / "Rejected" / "PAY.md").exists()
    assert "payment" in (vault / "Rejected" / "PAY.md").read_text(encoding="utf-8").lower()


def test_action_other_is_recorded_as_done_without_running_anything(vault, monkeypatch):
    """`other` is contract-legal (schema C): "a human decision needs recording, no
    machine action". S1's request-approval skill emits it for hand-offs like "verify
    this sign-in yourself" — found live when the first `--once` tick produced two.
    Approving one is a completed decision, so Rejected/ would say the opposite of
    what happened in the one folder that means "the human declined"."""
    _write_approval(vault, name="OTHER_verify.md",
                    body=APPROVAL.replace("action: send_email", "action: other"))
    (vault / "Plans" / "PLAN_demo.md").write_text("---\nstatus: draft\n---\n",
                                                  encoding="utf-8")
    called = False

    def _never(pkg, path):
        nonlocal called
        called = True
        return (0, "{}")

    monkeypatch.setattr(ex, "_run_cli", _never)

    results = ex.scan_once()

    assert called is False                             # no package, nothing to run
    assert (vault / "Done" / "OTHER_verify.md").exists()
    assert (vault / "Done" / "PLAN_demo.md").exists()  # the plan still travels
    assert list((vault / "Rejected").glob("*.md")) == []
    assert results[0]["status"] == "recorded"

    entry = _log_entries(vault)[-1]
    assert entry["approval_status"] == "approved"
    assert entry["approved_by"] == "human"
    assert entry["result"] == "success"


def test_an_expired_no_op_approval_is_still_refused(vault, monkeypatch):
    """One expiry rule for every action. `other` costs nothing to run, but a warrant
    whose mandate ran out last week is stale regardless of what it authorises."""
    _write_approval(vault, name="OTHER_stale.md", expires="2020-01-01T00:00:00Z",
                    body=APPROVAL.replace("action: send_email", "action: other"))
    monkeypatch.setattr(ex, "_run_cli", lambda pkg, path: (0, "{}"))

    ex.scan_once()

    assert (vault / "Rejected" / "OTHER_stale.md").exists()


def test_missing_expires_is_refused(vault, monkeypatch):
    body = APPROVAL.replace("expires: {expires}\n", "")
    _write_approval(vault, body=body)
    monkeypatch.setattr(ex, "_run_cli", lambda pkg, path: (0, "{}"))

    ex.scan_once()

    assert (vault / "Rejected" / "EMAIL_demo.md").exists()


def test_non_approval_file_is_refused(vault, monkeypatch):
    _write_approval(vault, name="NOTE.md",
                    body=APPROVAL.replace("type: approval_request", "type: manual"))
    monkeypatch.setattr(ex, "_run_cli", lambda pkg, path: (0, "{}"))

    ex.scan_once()

    assert (vault / "Rejected" / "NOTE.md").exists()


# ── the ratified exit-code taxonomy (mcp-tools.md): 0 ok, 2 terminal, 1 transport ──

def test_exit_2_terminal_refusal_escalates_and_says_do_not_retry(vault, monkeypatch):
    _write_approval(vault)
    monkeypatch.setattr(ex, "_run_cli",
                        lambda pkg, path: (2, '{"status":"refused","reason":"rate limit"}'))

    ex.scan_once()

    escalated = _escalated(vault)
    text = escalated.read_text(encoding="utf-8")
    assert "priority: high" in text
    assert "rate limit" in text
    assert "retry" in text.lower()
    assert _log_entries(vault)[-1]["result"] == "failure"


def test_exit_1_transport_failure_escalates_to_needs_action_high(vault, monkeypatch):
    _write_approval(vault)
    monkeypatch.setattr(ex, "_run_cli", lambda pkg, path: (1, "gmail 503"))

    ex.scan_once()

    text = _escalated(vault).read_text(encoding="utf-8")
    assert "priority: high" in text
    assert "gmail 503" in text


def test_escalation_uses_schema_a_and_names_the_original(vault, monkeypatch):
    """vault-folders.md: `type: system` exists precisely for "an MCP call that
    errored after approval". The escalation must be a valid action item, and must
    still point at the warrant it came from."""
    _write_approval(vault)
    monkeypatch.setattr(ex, "_run_cli", lambda pkg, path: (1, "gmail 503"))

    ex.scan_once()

    escalated = _escalated(vault)
    text = escalated.read_text(encoding="utf-8")
    assert escalated.name.startswith("SYSTEM_")        # <TYPE> = uppercased `type`
    assert "type: system" in text
    assert "source: executor" in text
    assert "status: pending" in text
    assert "EMAIL_demo.md" in text                     # traceable to the warrant


# ── claim-by-move: safe to run twice, safe to crash ─────────────────────────

def test_file_is_claimed_before_execution(vault, monkeypatch):
    _write_approval(vault)
    seen = {}

    def _capture(pkg, path):
        seen["approved_still_there"] = any((vault / "Approved").glob("*.md"))
        seen["path_parent"] = Path(path).parent.name
        return (0, '{"status":"sent"}')

    monkeypatch.setattr(ex, "_run_cli", _capture)

    ex.scan_once()

    assert seen["approved_still_there"] is False       # claimed first
    assert seen["path_parent"] == "executor"


def test_second_scan_does_nothing(vault, monkeypatch):
    _write_approval(vault)
    monkeypatch.setattr(ex, "_run_cli", lambda pkg, path: (0, '{"status":"sent"}'))
    ex.scan_once()
    assert ex.scan_once() == []


def test_crash_after_claim_does_not_refire(vault, monkeypatch):
    """A claimed file left behind by a killed process must never be executed again
    by a later scan — the scan only ever reads Approved/."""
    _write_approval(vault)

    def _boom(pkg, path):
        raise KeyboardInterrupt("killed mid-send")

    monkeypatch.setattr(ex, "_run_cli", _boom)
    with pytest.raises(KeyboardInterrupt):
        ex.scan_once()

    assert list((vault / "Approved").glob("*.md")) == []
    monkeypatch.setattr(ex, "_run_cli", lambda pkg, path: (0, '{"status":"sent"}'))
    assert ex.scan_once() == []                        # nothing re-fires


def test_every_approved_file_is_processed(vault, monkeypatch):
    for n in ("EMAIL_a.md", "EMAIL_b.md", "EMAIL_c.md"):
        _write_approval(vault, name=n)
    monkeypatch.setattr(ex, "_run_cli", lambda pkg, path: (0, '{"status":"sent"}'))

    results = ex.scan_once()

    assert len(results) == 3
    assert len(list((vault / "Done").glob("EMAIL_*.md"))) == 3


# ── durability: a move must never destroy an existing record ────────────────

def test_move_does_not_clobber_an_existing_file(vault, monkeypatch):
    """vault-folders.md D2: never write onto a path that already exists. A second
    warrant of the same name must not erase the first one's audit trail."""
    (vault / "Done" / "EMAIL_demo.md").write_text("FIRST RECORD", encoding="utf-8")
    _write_approval(vault)
    monkeypatch.setattr(ex, "_run_cli", lambda pkg, path: (0, '{"status":"sent"}'))

    ex.scan_once()

    assert (vault / "Done" / "EMAIL_demo.md").read_text(encoding="utf-8") == "FIRST RECORD"
    assert len(list((vault / "Done").glob("EMAIL_demo*.md"))) == 2


def test_plan_ref_cannot_escape_the_plans_folder(vault, monkeypatch):
    """`plan_ref` is model-written text inside a file. A traversal would let it
    drag a secret into Done/ — and the vault syncs to a cloud VM at Platinum."""
    secret = vault.parent / "secrets_stub.txt"
    secret.write_text("TOKEN", encoding="utf-8")
    _write_approval(vault, body=APPROVAL.replace(
        "plan_ref: PLAN_demo.md", "plan_ref: ../../secrets_stub.txt"))
    monkeypatch.setattr(ex, "_run_cli", lambda pkg, path: (0, '{"status":"sent"}'))

    ex.scan_once()

    assert secret.exists()                             # not moved
    assert list((vault / "Done").glob("*.txt")) == []


# ── the CLI seam ────────────────────────────────────────────────────────────

def test_a_byte_order_mark_does_not_void_the_warrant(vault, monkeypatch):
    """Found live, not imagined: the first end-to-end run rejected a valid warrant
    for `type=None` because the file began with U+FEFF, so `---` != `---`. Windows
    editors and PowerShell 5.1 both write that BOM. Fail-closed, but for a reason
    no human would ever guess from the rejection message."""
    path = _write_approval(vault)
    path.write_text("\ufeff" + path.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(ex, "_run_cli", lambda pkg, path: (0, '{"status":"sent"}'))

    ex.scan_once()

    assert (vault / "Done" / "EMAIL_demo.md").exists()


def test_non_json_stdout_is_survivable(vault, monkeypatch):
    _write_approval(vault)
    monkeypatch.setattr(ex, "_run_cli", lambda pkg, path: (0, "not json at all"))

    results = ex.scan_once()

    assert (vault / "Done" / "EMAIL_demo.md").exists()
    assert results[0]["status"]                        # some status, not a crash


def test_cli_timeout_is_treated_as_transport_failure(vault, monkeypatch):
    import subprocess

    _write_approval(vault)

    def _timeout(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd, 120)

    monkeypatch.setattr(ex.subprocess, "run", _timeout)

    ex.scan_once()

    text = _escalated(vault).read_text(encoding="utf-8")
    assert "priority: high" in text
    assert "timed out" in text.lower()


def test_run_cli_builds_the_contract_command(vault, monkeypatch):
    captured = {}

    class _Done:
        returncode = 0
        stdout = '{"status":"sent"}'
        stderr = ""

    def _fake_run(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["timeout"] = kwargs.get("timeout")
        return _Done()

    monkeypatch.setattr(ex.subprocess, "run", _fake_run)

    ex._run_cli("mcp/email", Path("some/EMAIL_demo.md"))

    assert captured["cmd"][:5] == ["uv", "run", "--project", "mcp/email", "python"]
    assert captured["cmd"][5:7] == ["-m", "email_mcp.cli"]
    assert "execute" in captured["cmd"]
    assert "--approval-file" in captured["cmd"]
    assert captured["timeout"] == 120
