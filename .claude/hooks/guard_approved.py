#!/usr/bin/env python
"""PreToolUse hook: nothing but a human may put a file into Approved/.

`approval_executor.py` treats any file in `AI_Employee_Vault/Approved/` as a warrant
the human signed, and fires it with NO model in the path. That trust is only earned
if the *only* way into that folder is Mustafa dragging a file there in Obsidian.

Without this hook the headless employee has everything it needs to forge a warrant:
it may write `Pending_Approval/EMAIL_x.md` (legitimate) and it may run `mv`
(legitimate — claim-by-move is the whole lifecycle). Composing those two lets it
approve itself. Permission globs cannot see this, because a Bash `mv` is opaque to
the file-tool path rules.

So: no shell command in this repo may name Approved/. Reading it is covered by
Glob/Read, which stay allowed — this hook only closes the shell door.

ponytail: blunt substring match, deliberately. A cleverer parser that tried to allow
"read-only" shell commands would be a bypass surface — every quoting trick becomes an
attack. If a real workflow ever needs shell access to Approved/, add a named
exception here rather than loosening the match.
"""

import json
import re
import sys

# `Approved` as a path segment: AI_Employee_Vault/Approved, .\Approved\, "Approved/"
APPROVED = re.compile(r"(^|[/\\\s\"'])Approved([/\\\s\"']|$)", re.IGNORECASE)

SHELL_TOOLS = {"Bash", "PowerShell"}


def deny(reason: str) -> None:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))


def main() -> None:
    try:
        event = json.load(sys.stdin)
    except Exception:
        print(json.dumps({}))       # unreadable event: not our business, stay quiet
        return

    tool = event.get("tool_name", "")
    if tool not in SHELL_TOOLS:
        print(json.dumps({}))
        return

    tool_input = event.get("tool_input") or {}
    command = str(tool_input.get("command", ""))
    if APPROVED.search(command):
        deny(
            "Blocked: shell commands may not touch AI_Employee_Vault/Approved/. "
            "Only a human moves a file into Approved/ — that move IS the approval, "
            "and approval_executor.py executes it with no model in the path. "
            "To request an action, write the approval file into Pending_Approval/ "
            "and stop; Mustafa moves it. To inspect Approved/, use Glob or Read."
        )
        return

    print(json.dumps({}))


if __name__ == "__main__":
    main()
