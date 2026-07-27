"""Approved/ → the MCP CLI that can do it → Done/, Rejected/ or Needs_Action/.

This module is the seam where "a human approved this" becomes "this happened", so
it holds two rules that no other file may relax:

1. **No model in the path.** The frontmatter of the approval file IS the warrant.
   Nothing here asks Claude anything, infers a recipient, or fills in a blank. The
   human approved the bytes they read; those bytes are what execute.
2. **The executor never acts itself.** It shells out to an MCP package's CLI. An
   action with no package (payments, forever) dies here rather than finding a hand.

Claim-by-move (vault-folders.md): a file is moved into `In_Progress/executor/`
BEFORE anything is parsed or run. A crash mid-send therefore leaves the warrant
claimed, not queued — at-most-once beats at-least-once when "once" is an email.

Exit codes are the ratified taxonomy in mcp-tools.md: 0 executed, 2 terminal
refusal (never retry), 1 retryable transport failure. We escalate both non-zero
codes to a human and retry neither; see `_escalate` for why.
"""

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

# `_local_now` is private only because nothing outside vaultio needed a TZ-aware
# "today" before now; REQ_S4_vaultio_shared_helpers asks S3 to promote it.
from vaultio.core import _local_now, atomic_write, audit, repo_root

from .config import settings

EXIT_OK, EXIT_FAILED, EXIT_REFUSED = 0, 1, 2
CLI_TIMEOUT = 120

# The whole allow-list of things this machine can be made to do. An action absent
# from here has no hand attached to it and is refused — that is the point of the
# table, not an oversight. `payment` will never appear (Constitution: DRY_RUN forever).
MCP_BY_ACTION = {"send_email": "mcp/email"}

# `other` is a contract-legal action (vault-folders.md schema C) meaning "a human
# decision needs recording, no machine action". S1's request-approval skill emits it
# for hand-offs like "verify this sign-in yourself". Approving one is a completed
# decision, so it belongs in Done/ — filing it under Rejected/ would read as "the
# human declined" in the one folder whose whole meaning is that they did.
NO_OP_ACTIONS = {"other"}

ACTION_TYPE = "approval_executed"   # distinct from the CLI's own `email_send` line,
# so the executor's audit entries can never be miscounted as sends against a rate limit.


# ── parsing ──────────────────────────────────────────────────────────────────

def _frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Flat `key: value` map between the first two `---`, plus the body.

    Same deliberate non-YAML reader the email CLI uses: a warrant is a flat string
    map, and a full YAML engine (anchors, tags, type coercion) has no business
    deciding what an authorisation says.

    The BOM strip is not cosmetic. Windows editors (and PowerShell 5.1's
    `-Encoding utf8`) prefix U+FEFF, which makes the opening `---` not equal
    `---`, which makes a perfectly good warrant parse as "no frontmatter at all".
    Found live: an approved send was rejected for having `type=None`.
    """
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    fields: dict[str, str] = {}
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return fields, "\n".join(lines[i + 1:]).strip()
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        key, sep, value = stripped.partition(":")
        if sep:
            fields[key.strip()] = value.strip().strip("'\"")
    return {}, text          # unterminated frontmatter: no warrant at all


# ── moving files without ever destroying one ─────────────────────────────────

def _move(src: Path, dest_dir: Path) -> Path:
    """Move, suffixing `_2`, `_3`, … rather than overwriting (vault-folders.md D2).

    Two warrants named `EMAIL_demo.md` a week apart are ordinary. Letting the second
    land on the first would erase the only record that the first ever ran.
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / src.name
    n = 2
    while target.exists():
        target = dest_dir / f"{src.stem}_{n}{src.suffix}"
        n += 1
    src.replace(target)
    return target


def _plan_for(vault: Path, plan_ref: str) -> Path | None:
    """Resolve `plan_ref` inside Plans/, or None if it points anywhere else.

    `plan_ref` is model-written text sitting in a file. `../../.env` there would make
    the executor carry a secret into `Done/` — and the vault syncs to a cloud VM at
    Platinum, so that is a publish, not a copy.
    """
    if not plan_ref:
        return None
    plans = (vault / "Plans").resolve()
    candidate = (plans / plan_ref).resolve()
    if not candidate.is_relative_to(plans) or not candidate.is_file():
        return None
    return candidate


# ── the subprocess seam ──────────────────────────────────────────────────────

def _run_cli(pkg: str, path: Path) -> tuple[int, str]:
    """`uv run --project <pkg> python -m <pkg>_mcp.cli execute --approval-file <path>`.

    The single place this module touches the outside world, which is why every test
    above monkeypatches exactly here. Timeouts and a missing `uv` both come back as
    exit 1 — the warrant was fine, the machinery was not.
    """
    module = f"{Path(pkg).name}_mcp.cli"
    cmd = ["uv", "run", "--project", pkg, "python", "-m", module,
           "execute", "--approval-file", str(path)]
    try:
        done = subprocess.run(cmd, capture_output=True, text=True,
                              timeout=CLI_TIMEOUT, cwd=repo_root(), check=False)
    except subprocess.TimeoutExpired:
        return EXIT_FAILED, (f"{module} timed out after {CLI_TIMEOUT}s — no way to "
                             "tell whether it acted before dying")
    except OSError as exc:
        return EXIT_FAILED, f"cannot launch {module}: {exc}"
    return done.returncode, (done.stdout or done.stderr or "").strip()


# ── outcomes ─────────────────────────────────────────────────────────────────

def _reject(claimed: Path, vault: Path, reason: str, dry_run: bool) -> dict:
    """Warrant invalid: it never reached the CLI and never will."""
    _move(claimed, vault / "Rejected")
    audit(ACTION_TYPE, claimed.name, {"stage": "warrant_validation"},
          approval_status="invalid", approved_by="human", dry_run=dry_run,
          result="failure", error=reason, actor="executor")
    return {"status": "rejected", "file": claimed.name, "reason": reason}


def _finish(claimed: Path, vault: Path, fields: dict[str, str], action: str,
            dry_run: bool) -> Path:
    """File a handled warrant in `Done/` and log who authorised it.

    `approval_status="approved"`, `approved_by="human"` is the pair that proves HITL
    happened — it is written here and nowhere else, so the trail cannot claim an
    authorisation the executor did not actually act on.
    """
    plan = _plan_for(vault, fields.get("plan_ref", ""))
    if plan is not None:
        _move(plan, vault / "Done")          # a plan travels with the item it serves
    done = _move(claimed, vault / "Done")
    audit(ACTION_TYPE, claimed.name, {"action": action, "moved_to": done.name},
          approval_status="approved", approved_by="human", dry_run=dry_run,
          result="success", actor="executor")
    return done


def _escalate(claimed: Path, vault: Path, action: str, code: int, output: str,
              dry_run: bool) -> dict:
    """Write a schema-A `system` item so the failure lands in front of a human.

    Deliberately no automatic retry, for either code. Exit 2 is terminal by
    definition. Exit 1 the contract permits retrying — but a transport failure is
    exactly the case where the send may have landed and the *report* was lost, and
    a duplicate email costs more than a delay. A human re-approves, or nothing does.

    The warrant stays in `In_Progress/executor/`: it is neither done nor
    human-declined, and moving it back to `Approved/` would be the executor
    approving its own work.
    """
    terminal = code == EXIT_REFUSED
    verdict = ("exit 2 — terminal refusal. Re-running this warrant will fail the "
               "same way; do NOT retry it unchanged."
               if terminal else
               "exit 1 — transport failure. The send may or may not have landed, "
               "so the executor will not retry it automatically.")
    date = _local_now().date().isoformat()
    name = f"SYSTEM_{claimed.stem}_{date}.md"
    # Fences, not inline: CLI output is arbitrary text. Neutralise any fence it
    # contains rather than letting it break out into the surrounding markdown.
    detail = (output or "(no output)").replace("```", "'''")

    doc = f"""---
type: system
source: executor
received: {_local_now().isoformat(timespec="seconds")}
priority: high
status: pending
---

# Approved action failed: `{action}`

The warrant **{claimed.name}** was approved by a human and handed to its MCP
package, which {verdict}

It is parked at `In_Progress/executor/{claimed.name}` — claimed, so no later scan
will fire it again.

**What the CLI reported:**

```
{detail}
```

## Suggested Actions
- [ ] Read the reason above and decide whether the action still needs to happen.
- [ ] If it does: fix the cause, then move the warrant back through
      `Pending_Approval/` → `Approved/` yourself. Only a human may put a file in
      `Approved/`.
- [ ] If it does not: move the warrant to `Rejected/` and close this item.
"""
    escalation = vault / "Needs_Action" / name
    n = 2
    while escalation.exists():
        escalation = vault / "Needs_Action" / f"SYSTEM_{claimed.stem}_{date}_{n}.md"
        n += 1
    atomic_write(escalation, doc)

    audit(ACTION_TYPE, claimed.name, {"action": action, "exit_code": code},
          approval_status="approved", approved_by="human", dry_run=dry_run,
          result="failure", error=detail[:500], actor="executor")
    return {"status": "failed", "file": claimed.name, "exit_code": code,
            "escalated_to": escalation.name}


# ── the scan ─────────────────────────────────────────────────────────────────

def scan_once() -> list[dict]:
    """Process every warrant currently in `Approved/`. Safe to run on a timer.

    Only `Approved/` is ever read. Files already claimed in `In_Progress/executor/`
    are invisible here by construction, which is what makes a mid-send crash
    non-repeating rather than a double-send.
    """
    s = settings()
    vault = s.vault
    results: list[dict] = []

    for approved in sorted((vault / "Approved").glob("*.md")):
        claimed = _move(approved, vault / "In_Progress" / "executor")

        try:
            text = claimed.read_text(encoding="utf-8")
        except OSError as exc:
            results.append(_reject(claimed, vault, f"cannot read warrant: {exc}",
                                   s.dry_run))
            continue

        fields, _body = _frontmatter(text)
        action = fields.get("action", "")

        if fields.get("type") != "approval_request":
            results.append(_reject(
                claimed, vault,
                f"not an approval request: type={fields.get('type')!r}", s.dry_run))
            continue

        if action not in MCP_BY_ACTION and action not in NO_OP_ACTIONS:
            reason = (f"action {action!r} has no MCP package — refusing. Payments "
                      "are DRY_RUN forever and have no executor by design."
                      if action == "payment" else
                      f"unknown action {action!r} — no MCP package handles it")
            results.append(_reject(claimed, vault, reason, s.dry_run))
            continue

        expires = fields.get("expires", "")
        if not expires:
            results.append(_reject(claimed, vault,
                                   "warrant has no `expires` — refusing an "
                                   "open-ended mandate", s.dry_run))
            continue
        if _expired(expires):
            results.append(_reject(
                claimed, vault,
                f"warrant expired or unreadable: expires={expires!r}", s.dry_run))
            continue

        if action in NO_OP_ACTIONS:
            # Nothing to run: the approval WAS the act. Recorded, filed, no CLI.
            done = _finish(claimed, vault, fields, action, s.dry_run)
            results.append({"status": "recorded", "file": done.name,
                            "action": action})
            continue

        code, output = _run_cli(MCP_BY_ACTION[action], claimed)

        if code != EXIT_OK:
            results.append(_escalate(claimed, vault, action, code, output, s.dry_run))
            continue

        done = _finish(claimed, vault, fields, action, s.dry_run)

        try:
            result = json.loads(output)
        except ValueError:
            result = None
        if not isinstance(result, dict):
            # The action succeeded (exit 0 said so); only the report is unreadable.
            # Losing the whole run over unparseable stdout would be the tail wagging.
            result = {"status": "unknown", "raw": output}
        results.append(result)

    return results


def _expired(expires: str) -> bool:
    """True if the deadline has passed, or cannot be read at all.

    Unparseable counts as expired: a warrant whose lifetime we cannot determine is
    not a warrant with an unlimited lifetime. The email CLI re-checks this too —
    two independent refusals, because one bad clock here should not be enough.
    """
    try:
        deadline = datetime.fromisoformat(expires)
    except ValueError:
        return True
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=UTC)
    return deadline <= datetime.now(UTC)


def main() -> int:
    for result in scan_once():
        print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
