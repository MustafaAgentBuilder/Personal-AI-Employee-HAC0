"""The heartbeat: watchers → is there work? → wake Claude → execute what a human approved.

Four seams, in this order, once per tick:

1. **Watchers first.** They are what turns the outside world into files. Reading the
   queue before running them means every new item waits a whole tick.
2. **Wake only if there is work.** `claude -p` costs tokens; an empty inbox must cost
   nothing, or a 10-minute schedule burns budget all night achieving nothing.
3. **One wake for the whole queue**, not one per item — the triage skill iterates.
4. **Executor last, always.** Approvals appear because a *human* moved a file, which
   has nothing to do with new work arriving. Gating the scan on `pending_items()`
   would strand everything approved overnight.

Nothing here decides what to do about an item; that is the model's job, driven by
skills. Nothing here decides whether an action may happen; that is the human's job,
expressed by moving a file into `Approved/`. This module only makes the two meet.
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from vaultio.core import audit, repo_root

from . import approval_executor
from .approval_executor import _frontmatter
from .config import child_env, settings

WAKE_TIMEOUT = 900          # `claude -p` on a full inbox; longer than any real triage
EXIT_FAILED = 1             # process-level taxonomy, mcp-tools.md

WAKE_PROMPT = (
    "Triage the inbox. Work every pending item in AI_Employee_Vault/Needs_Action/ "
    "to a plan, following your skills and Company_Handbook.md. Anything sensitive "
    "gets an approval file, never a direct action."
)


# ── the queue ────────────────────────────────────────────────────────────────

def pending_items() -> list[Path]:
    """Action items still waiting for a first look.

    An item with no `status` counts as pending: a malformed item that is silently
    never worked is worse than one that gets looked at twice.
    """
    items = []
    for path in sorted((settings().vault / "Needs_Action").glob("*.md")):
        try:
            fields, _ = _frontmatter(path.read_text(encoding="utf-8"))
        except OSError:
            continue                        # unreadable now; next tick will retry
        if fields.get("status", "pending") == "pending":
            items.append(path)
    return items


# ── subprocess seams ─────────────────────────────────────────────────────────

def _run_watchers() -> int:
    """One watcher pass, in its own process.

    A child process rather than an import: watchers are S2's zone with their own
    lockfile and venv, and a watcher that segfaults or hangs must not take the
    orchestrator with it. `--once` because the schedule is our job, not theirs.

    The script path is repo-relative on purpose. `--project watchers` selects the
    *environment*, not the working directory — the first live tick ran with
    `run_watchers.py` and died on `can't open file
    'P:\\Hackathon-00\\run_watchers.py'`, so the whole perception layer was down
    while the tick reported success.
    """
    done = subprocess.run(
        ["uv", "run", "--project", "watchers", "python",
         "watchers/run_watchers.py", "--once"],
        cwd=repo_root(), env=child_env(), capture_output=True, text=True,
        timeout=300, check=False)
    for line in (done.stdout or "").splitlines():
        print(f"[watchers] {line}")
    if done.returncode != 0:
        print(f"[watchers] exit {done.returncode}: {(done.stderr or '').strip()[:400]}")
    return done.returncode


def wake_claude(prompt: str) -> int:
    """Run the reasoning loop headless in the repo root. Returns an exit code.

    Never raises: this is called from an unattended loop, and every failure mode
    here (no `claude` on PATH, a hung session, a non-zero exit) is something the
    next scheduled tick can retry. Crashing instead would just mean Task Scheduler
    re-runs us into the same wall while the audit trail says nothing.
    """
    s = settings()
    try:
        done = subprocess.run([s.claude_bin, "-p", prompt], cwd=repo_root(),
                              env=child_env(), capture_output=True, text=True,
                              timeout=WAKE_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        print(f"[claude] no answer in {WAKE_TIMEOUT}s — abandoning this wake")
        return 124                          # conventional "timed out" exit code
    except OSError as exc:
        print(f"[claude] cannot launch {s.claude_bin!r}: {exc}")
        return EXIT_FAILED
    if done.stdout:
        print(done.stdout.rstrip())
    if done.returncode != 0:
        print(f"[claude] exit {done.returncode}: {(done.stderr or '').strip()[:400]}")
    return done.returncode


# ── one cycle ────────────────────────────────────────────────────────────────

def tick() -> dict:
    """One full cycle. Returns what happened; raises only on a programming error."""
    s = settings()

    try:
        watchers = _run_watchers()
        watcher_error = None if watchers == 0 else f"run_watchers exited {watchers}"
    except Exception as exc:                # noqa: BLE001 — a blind watcher must not
        # stop approved work from executing; that is the half of the tick that has a
        # human waiting on it.
        print(f"[watchers] ERROR: {exc}")
        watchers, watcher_error = EXIT_FAILED, f"{type(exc).__name__}: {exc}"

    items = pending_items()
    wake_exit = None
    if items:
        wake_exit = wake_claude(WAKE_PROMPT)
        audit("claude_woken", f"{len(items)} pending item(s)",
              {"pending_items": len(items), "exit_code": wake_exit},
              dry_run=s.dry_run,
              result="success" if wake_exit == 0 else "failure",
              error=None if wake_exit == 0 else f"claude -p exited {wake_exit}",
              actor="orchestrator")

    executed = approval_executor.scan_once()

    # One heartbeat line per tick, even when the tick did nothing. Everything else
    # in this system is audited only when it acts, which makes the two states that
    # matter most indistinguishable: "quiet inbox" and "the schedule stopped firing
    # three days ago". A silence you cannot tell from health is not evidence.
    # It is also the only proof that a *scheduled* (not hand-run) tick happened.
    failure = watcher_error or (None if wake_exit in (None, 0)
                                else f"claude -p exited {wake_exit}")
    audit("tick", "orchestrator --once",
          {"watchers_exit": watchers, "pending_items": len(items),
           "woken": wake_exit is not None, "executed": len(executed)},
          dry_run=s.dry_run, result="failure" if failure else "success",
          error=failure, actor="orchestrator")

    return {"watchers": watchers, "pending_items": len(items),
            "woken": wake_exit is not None, "wake_exit": wake_exit,
            "executed": executed}


# ── entry point ──────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="aiemp-orchestrator")
    ap.add_argument("--once", action="store_true", help="one tick, then exit")
    args = ap.parse_args(argv)

    if args.once:
        print(json.dumps(tick(), ensure_ascii=False, default=str))
        return 0

    # Long-running mode is for a terminal Mustafa is watching. Unattended runs use
    # `--once` under Task Scheduler instead: a process that has been alive for three
    # days is a process nobody can be sure is still working.
    while True:
        try:
            print(json.dumps(tick(), ensure_ascii=False, default=str))
        except KeyboardInterrupt:
            raise
        except Exception as exc:            # noqa: BLE001 — one bad tick must not end
            print(f"[tick] ERROR: {exc}")   # the loop; the next one may well work.
        time.sleep(settings().poll_seconds)


if __name__ == "__main__":
    sys.exit(main())
