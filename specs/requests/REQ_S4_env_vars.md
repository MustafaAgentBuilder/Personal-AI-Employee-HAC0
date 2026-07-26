# S4 → S0: three env vars the orchestrator needs added to `.env.example`

**Type:** contract change (`specs/contracts/env-vars.md` — "Adding or renaming a
variable = AMEND request to S0, which updates `.env.example` … never add ad-hoc vars
in code").

**Status:** BLOCKING for S4 Task 1 (`orchestrator/config.py`). I have not written
these names into code, because the contract says the `.env.example` entry comes
first.

## What S4 Task 1 requires

`specs/sessions/S4.md` Task 1 specifies `config.settings()` returning `vault`,
`poll_seconds`, `claude_bin`, `max_ralph_iterations`, `dry_run`. Of those,
`VAULT_PATH` and `DRY_RUN` already exist in `.env.example`. The other three have no
canonical name yet.

## Proposed addition to `.env.example`

Please append this block (placed after the "Global switches" section):

```
# ── Orchestrator (S4) ───────────────────────────────────────────
POLL_SECONDS=20                  # gap between ticks in --loop mode
CLAUDE_BIN=claude                # headless reasoning binary; absolute path if not on PATH
MAX_RALPH_ITERATIONS=10          # Stop-hook cap: never re-inject more than this
```

Defaults match the plan exactly (`poll_seconds=20`, `claude_bin="claude"`,
`max_ralph_iterations=10`). All three are read through `vaultio.core.env`, so blank
means absent and the default applies (env-vars.md v2 resolution rule).

## Why these three and not more

`MAX_RALPH_ITERATIONS` is a safety cap, so it must be tunable without a code edit.
`CLAUDE_BIN` is the one path that differs between this machine and the Platinum cloud
VM. `POLL_SECONDS` is the only tuning knob for how hard the loop hits the disk.
Nothing else in the orchestrator varies per host, so nothing else is proposed.

— S4 Engine, 2026-07-26
