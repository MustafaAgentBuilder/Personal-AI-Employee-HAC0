"""One tick: watchers → is there work? → wake Claude → execute what a human approved.

No test here may launch a real model or a real watcher. Every subprocess boundary
(`_run_watchers`, `wake_claude`, `subprocess.run`) is a named module attribute for
exactly that reason — a suite that can spend money or send mail is a suite nobody
runs.
"""

import json
import subprocess
from pathlib import Path

import pytest

from aiemp_orchestrator import orchestrator as orch

# Captured before the fixture stubs them out: the seam tests below study the REAL
# functions with only `subprocess.run` mocked, so they must not pick up the stubs.
REAL_RUN_WATCHERS = orch._run_watchers
REAL_WAKE_CLAUDE = orch.wake_claude

ITEM = """---
type: email
source: gmail_watcher
received: 2026-07-26T10:00:00Z
priority: normal
status: {status}
---

Something to do.
"""


@pytest.fixture()
def vault(tmp_path: Path, monkeypatch):
    for d in ("Needs_Action", "Approved", "Rejected", "Done", "Logs",
              "In_Progress/executor", "Plans"):
        (tmp_path / d).mkdir(parents=True)
    monkeypatch.setenv("VAULT_PATH", str(tmp_path))
    monkeypatch.setenv("TZ", "UTC")
    # Default every outside-world seam to a no-op; each test re-arms the one it studies.
    monkeypatch.setattr(orch, "_run_watchers", lambda: 0)
    monkeypatch.setattr(orch, "wake_claude", lambda prompt: 0)
    return tmp_path


def _item(vault: Path, name: str, status: str = "pending") -> Path:
    p = vault / "Needs_Action" / name
    p.write_text(ITEM.format(status=status), encoding="utf-8")
    return p


def _log_entries(vault: Path) -> list[dict]:
    entries = []
    for log in sorted((vault / "Logs").glob("*.json")):
        entries += [json.loads(line)
                    for line in log.read_text(encoding="utf-8").splitlines()
                    if line.strip()]
    return entries


# ── the queue ───────────────────────────────────────────────────────────────

def test_pending_items_finds_only_pending(vault):
    _item(vault, "EMAIL_a.md")
    _item(vault, "EMAIL_b.md", status="in_progress")
    _item(vault, "EMAIL_c.md", status="done")

    assert [p.name for p in orch.pending_items()] == ["EMAIL_a.md"]


def test_empty_queue_does_not_wake_claude(vault, monkeypatch):
    """Waking a model costs tokens. An empty inbox must cost nothing, or an
    every-10-minutes schedule burns budget all night doing nothing."""
    woken = []
    monkeypatch.setattr(orch, "wake_claude", lambda prompt: woken.append(prompt) or 0)

    result = orch.tick()

    assert woken == []
    assert result["woken"] is False


def test_pending_items_wake_claude_exactly_once(vault, monkeypatch):
    _item(vault, "EMAIL_a.md")
    _item(vault, "EMAIL_b.md")
    woken = []
    monkeypatch.setattr(orch, "wake_claude", lambda prompt: woken.append(prompt) or 0)

    orch.tick()

    assert len(woken) == 1                       # one session works the whole queue
    assert "triage" in woken[0].lower()
    assert "Needs_Action" in woken[0]


def test_watchers_run_before_the_queue_is_read(vault, monkeypatch):
    """A watcher that fires after the queue is read makes every new item wait a full
    tick — 10 minutes of latency for nothing."""
    monkeypatch.setattr(orch, "_run_watchers",
                        lambda: (_item(vault, "EMAIL_new.md"), 0)[1])
    woken = []
    monkeypatch.setattr(orch, "wake_claude", lambda prompt: woken.append(prompt) or 0)

    orch.tick()

    assert len(woken) == 1


def test_watcher_failure_does_not_stop_the_tick(vault, monkeypatch):
    def _boom():
        raise OSError("uv is not on PATH")

    monkeypatch.setattr(orch, "_run_watchers", _boom)
    scanned = []
    monkeypatch.setattr(orch.approval_executor, "scan_once",
                        lambda: scanned.append(1) or [])

    result = orch.tick()

    assert scanned == [1]                        # approvals still get executed
    assert result["watchers"] != 0


def _ticks(vault: Path) -> list[dict]:
    return [e for e in _log_entries(vault) if e["action_type"] == "tick"]


def test_every_tick_leaves_a_heartbeat_even_when_nothing_happened(vault):
    """"Quiet inbox" and "the schedule stopped firing three days ago" produce the
    same silence in every other log line. A silence you cannot tell from health is
    not evidence — and this line is also the only proof a *scheduled* tick ran."""
    orch.tick()

    entry = _ticks(vault)[-1]
    assert entry["result"] == "success"
    assert entry["actor"] == "orchestrator"
    assert entry["parameters"] == {"watchers_exit": 0, "pending_items": 0,
                                   "woken": False, "executed": 0}


def test_a_broken_watcher_pass_marks_the_tick_failed(vault, monkeypatch):
    """A dead perception layer is silent by nature: no new items looks exactly like
    a quiet inbox. The first live tick ran with the watchers broken and every other
    signal said the tick had succeeded."""
    monkeypatch.setattr(orch, "_run_watchers", lambda: 2)

    orch.tick()

    entry = _ticks(vault)[-1]
    assert entry["result"] == "failure"
    assert entry["parameters"]["watchers_exit"] == 2
    assert "2" in entry["error"]


def test_a_failed_wake_marks_the_tick_failed(vault, monkeypatch):
    _item(vault, "EMAIL_a.md")
    monkeypatch.setattr(orch, "wake_claude", lambda prompt: 124)

    orch.tick()

    entry = _ticks(vault)[-1]
    assert entry["result"] == "failure"
    assert entry["parameters"]["woken"] is True


# ── the executor always runs ────────────────────────────────────────────────

def test_executor_runs_even_when_nothing_is_pending(vault, monkeypatch):
    """Approvals arrive by a human moving a file, not by new work appearing. Gating
    the executor on `pending_items()` would strand every approval made overnight."""
    scanned = []
    monkeypatch.setattr(orch.approval_executor, "scan_once",
                        lambda: scanned.append(1) or [])

    orch.tick()

    assert scanned == [1]


def test_executor_runs_after_the_wake(vault, monkeypatch):
    """Order matters: Claude may create an approval file, but only a human can move
    it to Approved/, so the executor scan after a wake is about work approved
    earlier — it must still happen, and it must happen last."""
    order = []
    _item(vault, "EMAIL_a.md")
    monkeypatch.setattr(orch, "wake_claude", lambda prompt: order.append("wake") or 0)
    monkeypatch.setattr(orch.approval_executor, "scan_once",
                        lambda: order.append("scan") or [])

    orch.tick()

    assert order == ["wake", "scan"]


# ── failures are logged, never raised ───────────────────────────────────────

def test_nonzero_wake_exit_is_logged_not_raised(vault, monkeypatch):
    _item(vault, "EMAIL_a.md")
    monkeypatch.setattr(orch, "wake_claude", lambda prompt: 3)

    result = orch.tick()                         # no exception

    assert result["wake_exit"] == 3
    entry = [e for e in _log_entries(vault) if e["action_type"] == "claude_woken"][-1]
    assert entry["result"] == "failure"


def test_every_wake_is_audited_with_the_item_count(vault):
    _item(vault, "EMAIL_a.md")
    _item(vault, "EMAIL_b.md")

    orch.tick()

    entry = [e for e in _log_entries(vault) if e["action_type"] == "claude_woken"][-1]
    assert entry["parameters"]["pending_items"] == 2
    assert entry["result"] == "success"
    assert entry["actor"] == "orchestrator"


def test_wake_timeout_is_survivable(vault, monkeypatch):
    """`claude -p` can hang. A hung wake must end the tick, not the process — Task
    Scheduler's next run is the recovery path."""
    def _timeout(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd, 900)

    monkeypatch.setattr(orch.subprocess, "run", _timeout)

    assert REAL_WAKE_CLAUDE("hello") != 0


def test_missing_claude_binary_is_survivable(vault, monkeypatch):
    def _missing(cmd, **kwargs):
        raise FileNotFoundError(cmd[0])

    monkeypatch.setattr(orch.subprocess, "run", _missing)

    assert REAL_WAKE_CLAUDE("hello") != 0


# ── the subprocess seams ────────────────────────────────────────────────────

def test_wake_claude_runs_headless_in_the_repo_root(vault, monkeypatch):
    captured = {}

    class _Done:
        returncode = 0
        stdout = "ok"
        stderr = ""

    def _fake_run(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["cwd"] = kwargs.get("cwd")
        captured["timeout"] = kwargs.get("timeout")
        return _Done()

    monkeypatch.setattr(orch.subprocess, "run", _fake_run)
    monkeypatch.setenv("CLAUDE_BIN", "claude")

    assert REAL_WAKE_CLAUDE("do the thing") == 0
    assert captured["cmd"] == ["claude", "-p", "do the thing"]
    assert (captured["cwd"] / "CLAUDE.md").exists()      # repo root, not the CWD
    assert captured["timeout"] == 900


def test_run_watchers_builds_the_contract_command(vault, monkeypatch):
    captured = {}

    class _Done:
        returncode = 0
        stdout = ""
        stderr = ""

    def _fake_run(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["cwd"] = kwargs.get("cwd")
        captured["env"] = kwargs.get("env") or {}
        return _Done()

    monkeypatch.setattr(orch.subprocess, "run", _fake_run)
    monkeypatch.setenv("VIRTUAL_ENV", r"P:\Hackathon-00\orchestrator\.venv")

    assert REAL_RUN_WATCHERS() == 0
    assert captured["cmd"] == ["uv", "run", "--project", "watchers",
                               "python", "watchers/run_watchers.py", "--once"]
    assert (captured["cwd"] / "CLAUDE.md").exists()
    # Repo-relative script path, not a bare name: `--project` picks the environment,
    # not the working directory. The first live tick died on
    # `can't open file 'P:\Hackathon-00\run_watchers.py'` while reporting success.
    assert (captured["cwd"] / captured["cmd"][5]).is_file()
    assert "VIRTUAL_ENV" not in captured["env"]     # else uv warns on every tick


def test_tick_reports_what_it_did(vault, monkeypatch):
    _item(vault, "EMAIL_a.md")
    monkeypatch.setattr(orch.approval_executor, "scan_once",
                        lambda: [{"status": "sent"}])

    result = orch.tick()

    assert result["pending_items"] == 1
    assert result["woken"] is True
    assert result["executed"] == [{"status": "sent"}]
