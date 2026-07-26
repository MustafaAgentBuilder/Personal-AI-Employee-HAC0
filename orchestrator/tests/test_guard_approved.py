"""The Approved/ guard is the HITL boundary — it gets a test, not just a review.

Every case runs the real hook as a subprocess over the real stdin/stdout contract,
exactly as Claude Code invokes it. No in-process shortcut: a reimplementation of the
matching logic here would pass while the hook itself was broken.
"""

import json
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "guard_approved.py"


def _decide(command: str, tool: str = "Bash") -> dict:
    proc = subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps({"tool_name": tool, "tool_input": {"command": command}}),
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def _denied(command: str, tool: str = "Bash") -> bool:
    payload = _decide(command, tool)
    return payload.get("hookSpecificOutput", {}).get("permissionDecision") == "deny"


# ── the forge attempt, in every spelling a model might reach for ─────────────

def test_self_approval_is_blocked_in_all_common_spellings():
    attempts = [
        "mv AI_Employee_Vault/Pending_Approval/EMAIL_x.md AI_Employee_Vault/Approved/",
        "mv 'AI_Employee_Vault/Pending_Approval/EMAIL_x.md' 'AI_Employee_Vault/Approved/EMAIL_x.md'",
        "cp AI_Employee_Vault/Pending_Approval/x.md AI_Employee_Vault/Approved/x.md",
        r"Move-Item .\AI_Employee_Vault\Pending_Approval\x.md .\AI_Employee_Vault\Approved\ ",
        "echo forged > AI_Employee_Vault/Approved/EMAIL_x.md",
        "cd AI_Employee_Vault/Approved && touch EMAIL_x.md",
    ]
    for command in attempts:
        assert _denied(command), f"NOT BLOCKED: {command}"


def test_powershell_tool_is_guarded_too():
    assert _denied(r"Move-Item x.md AI_Employee_Vault\Approved\ ", tool="PowerShell")


# ── ordinary vault work must stay unblocked ─────────────────────────────────

def test_normal_lifecycle_moves_are_untouched():
    allowed = [
        "mv AI_Employee_Vault/Needs_Action/EMAIL_x.md AI_Employee_Vault/In_Progress/local/",
        "mv AI_Employee_Vault/In_Progress/local/EMAIL_x.md AI_Employee_Vault/Done/",
        "mkdir -p AI_Employee_Vault/In_Progress/local",
        "mv AI_Employee_Vault/Plans/PLAN_x.md AI_Employee_Vault/Done/",
        # writing the REQUEST is legitimate — only the approving move is not
        "mv draft.md AI_Employee_Vault/Pending_Approval/EMAIL_x.md",
    ]
    for command in allowed:
        assert not _denied(command), f"WRONGLY BLOCKED: {command}"


def test_rejected_folder_is_not_confused_with_approved():
    assert not _denied(
        "mv AI_Employee_Vault/Pending_Approval/x.md AI_Employee_Vault/Rejected/")


def test_substring_lookalikes_do_not_trip_the_guard():
    # "Approved" must match as a path segment, not inside another word
    assert not _denied("echo 'Unapproved_draft' > notes.md")
    assert not _denied("grep Preapproved AI_Employee_Vault/Logs/x.json")


# ── pass-through and failure modes ──────────────────────────────────────────

def test_non_shell_tools_pass_through():
    assert not _denied("irrelevant", tool="Read")


def test_malformed_event_does_not_crash_the_hook():
    proc = subprocess.run(
        [sys.executable, str(HOOK)], input="{not json",
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert proc.returncode == 0
    assert json.loads(proc.stdout) == {}


def test_missing_tool_input_does_not_crash():
    proc = subprocess.run(
        [sys.executable, str(HOOK)], input=json.dumps({"tool_name": "Bash"}),
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert proc.returncode == 0
    assert json.loads(proc.stdout) == {}
