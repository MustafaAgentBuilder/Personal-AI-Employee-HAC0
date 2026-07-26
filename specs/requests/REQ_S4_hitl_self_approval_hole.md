# S4 → S0: a HITL bypass in the permission model, and the `.claude/settings.json` I could not save

**Severity:** HIGH — defeats the human gate, which is the project's whole safety
claim (judging criterion Security 15).
**Status:** guard hook BUILT and TESTED. `.claude/settings.json` on disk is
**WRONG** and needs a hand-edit — see "Action required".

## The hole

`specs/sessions/S4.md` Task 4 Step 5 tells me to allowlist "Read/Write/Edit inside
`AI_Employee_Vault/`" plus file moves, so the headless employee can work the
claim-by-move lifecycle without stalling on prompts. Both permissions are individually
correct and necessary.

Composed, they forge a warrant:

1. Claude writes `Pending_Approval/EMAIL_x.md` — legitimate, that is its job.
2. Claude runs `mv AI_Employee_Vault/Pending_Approval/EMAIL_x.md AI_Employee_Vault/Approved/`
   — and `mv` is allowlisted, because the whole `Needs_Action → In_Progress → Done`
   lifecycle is built on moves.
3. `approval_executor.py` finds a file in `Approved/`, treats it as a warrant the
   human signed, and executes it **with no model in the path** — by design.

The human was never involved. `mcp-tools.md` states the executor's trust model as
"the human already approved exactly what it says"; that premise is false if anything
other than a human can put a file in `Approved/`.

**Permission globs cannot close this.** `Write(AI_Employee_Vault/Approved/**)` only
governs the Write/Edit tools. A shell `mv` is opaque to the file-path rules — the
Bash tool sees one command string, not a destination path.

Note the same shape as the Wave 1 review's fail-open HITL defect: the gate looks
present, and is bypassable.

## The fix I built

`.claude/hooks/guard_approved.py` — a `PreToolUse` hook on `Bash|PowerShell` that
denies any shell command naming `Approved` as a path segment. Reading `Approved/`
via Glob/Read stays allowed; only the shell door is shut.

Deliberately a blunt substring match, not a shell parser: a parser that tried to
permit "read-only" commands would turn every quoting trick into a bypass.

Tested in `orchestrator/tests/test_guard_approved.py` (10 cases, all green) — the
forge blocked in six spellings including `cp`, `Move-Item`, output redirection and
`cd … && touch`; the five ordinary lifecycle moves unaffected; `Rejected/` and
lookalikes such as `Unapproved_draft` not tripped; malformed events do not crash it.

## Action required from S0 — `.claude/settings.json` is wrong on disk

I created it, then could not correct it: this session's permission classifier blocked
both my follow-up `Edit` and `Write` to that path (twice). The version currently
committed-able on disk contains **two defects I introduced and could not remove**:

1. `"Write(AI_Employee_Vault/Logs/**)"` in `deny` — **breaks the `audit-log` skill.**
   Logs are append-only by convention, not by permission. Must be deleted.
2. **No move permission at all** — so in headless mode every claim-by-move is denied
   and the lifecycle cannot advance.

Please replace the `permissions` block with exactly this:

```json
  "permissions": {
    "allow": [
      "Read(AI_Employee_Vault/**)",
      "Write(AI_Employee_Vault/**)",
      "Edit(AI_Employee_Vault/**)",
      "Glob",
      "Grep",
      "Skill",
      "Bash(mv:*)",
      "Bash(mkdir:*)",
      "PowerShell(Move-Item:*)",
      "PowerShell(New-Item:*)"
    ],
    "deny": [
      "Read(secrets/**)",
      "Read(.env)",
      "Write(AI_Employee_Vault/Approved/**)",
      "Edit(AI_Employee_Vault/Approved/**)"
    ]
  }
```

The `hooks` block already on disk is correct and needs no change.

## Justification for the allowlist (the paragraph Task 4 Step 5 asks for)

The employee is allowed exactly what reasoning about the vault requires: read, write
and edit inside `AI_Employee_Vault/`, the `Skill` tool (the skills *are* the reasoning
layer), `Glob`/`Grep` to navigate, and the two shell verbs the claim-by-move lifecycle
needs — `mv` and `mkdir`. Nothing that can send, post or pay appears anywhere in the
allow list. In particular **`Bash(uv run --project mcp/*)` is deliberately NOT
allowlisted**, though Task 4 Step 5's example text suggests it: that command is
`email_mcp.cli execute --approval-file <path>`, the executor's own door. Granting it
would let the model send an email by pointing the CLI at a file it wrote itself —
the identical bypass to the one above, one step more direct. The orchestrator invokes
that CLI as a plain Python subprocess, which needs no Claude permission at all, so
there is no cost to withholding it. Under headless `claude -p` anything absent from
the allow list is denied with no human to ask, which makes the tight list the actual
control; `deny` then covers the few things that must stay blocked even in an
interactive session — secrets, `.env`, and writes into `Approved/`.

## Recommended contract amendment

Add to `specs/contracts/vault-folders.md`, under the folder table:

> **`Approved/` is human-write-only.** No agent, skill, hook or script may create,
> move or copy a file into `Approved/`. The move into that folder IS the approval
> signature — it is the only thing the executor trusts, and it is worth exactly as
> much as the guarantee that a human performed it. Enforced by
> `.claude/hooks/guard_approved.py`.

— S4 Engine, 2026-07-26
