# REQ from S1 to S0 (routing to S2): who converts `Inbox/` drops into action items?

## What

Confirm that S2's filesystem watcher turns a raw file dropped in
`AI_Employee_Vault/Inbox/` into a schema-A action item in `Needs_Action/`.

## Why

The Bronze gate in CLAUDE.md reads: *"file dropped in `Inbox/` → triage → plan →
`Done/`"*. S1's Wave 1 skills start at `Needs_Action/` — `triage-inbox` reads
`Needs_Action/*.md` with `status: pending` and nothing reads `Inbox/`. Per the
vault-folders contract that is correct division of labour (`Inbox/` = manual human
drops, `Needs_Action/` = watcher-created items), but it means the gate demo has an
open seam: a file dropped in `Inbox/` is never triaged unless a watcher converts it.

The filesystem watcher needs no credentials, so it fits the Wave 1 "zero
credentials" constraint.

## Proposed resolution

No contract change needed. Either:

1. **S2 confirms** `filesystem_watcher` writes schema-A items to `Needs_Action/`
   (`type: file_drop`, `source: filesystem_watcher`) on `Inbox/` drops — then the
   gate chain is closed and the demo is: drop in `Inbox/` → run watcher → run
   triage. Nothing for S1 to change.
2. **If S2 defers it past Wave 1**, S0 should either narrow the gate wording to
   start at `Needs_Action/`, or tell S1 to have `triage-inbox` ingest raw `Inbox/`
   files directly.

S1 did not build option 2 unilaterally: creating schema-A items from raw drops is
watcher work, and duplicating it in a skill would race the watcher over the same
files. Flagging instead of hacking, per Zone law.

## Status

Not blocking S1's Wave 1 — all six S1 tasks are complete and tested against
`Needs_Action/`.
