#!/usr/bin/env python
"""Stop hook: block exit until the task file reaches Done/ or the cap is hit.

Reads the hook event on stdin, prints a decision as JSON on stdout.
Runs under bare system Python (no venv), so `aiemp_orchestrator.ralph` is kept
stdlib-only on purpose.

EVERY failure path here prints `{}` (allow exit). This hook fires on every Stop
event in this repo — including Mustafa's own interactive sessions. A hook that
raises, or that blocks on a bug, would make the repo unusable until someone
deleted the file. Allowing exit wrongly costs one wasted run; the orchestrator's
next tick picks the task up again.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "orchestrator" / "src"))


def main() -> None:
    try:
        json.load(sys.stdin)                    # event payload; unused today
    except Exception:
        pass

    try:
        from aiemp_orchestrator.ralph import bump_iteration, decide, load_state

        state = load_state()
        if state is None:
            print(json.dumps({}))               # nothing to enforce: allow exit
            return
        should_block, reason = decide(state, ROOT / "AI_Employee_Vault")
        if should_block:
            bump_iteration()
            print(json.dumps({"decision": "block", "reason": reason}))
        else:
            print(json.dumps({}))
    except Exception as exc:                    # noqa: BLE001 — deliberate catch-all
        print(json.dumps({}))
        print(f"ralph_stop: allowing exit after error: {exc}", file=sys.stderr)


if __name__ == "__main__":
    main()
