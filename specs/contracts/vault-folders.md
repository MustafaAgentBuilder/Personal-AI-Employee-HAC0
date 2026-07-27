# Contract: Vault Folders & File Schemas (v1)

**Status:** Ratified by S0, 2026-07-26. All sessions code against THIS file.
Changes require an AMEND request — never a local reinterpretation.

## Folder semantics & lifecycle

```
Inbox/            manual drops by the user (anything)
Needs_Action/     watcher/orchestrator-created action items (schema A)
In_Progress/<agent>/   claim-by-move: mover owns it; others MUST ignore it
Plans/            PLAN_*.md written by reasoning loop (schema B)
Pending_Approval/ approval requests awaiting the human (schema C)
Approved/         human moved file here → approval_executor MAY act on it
Rejected/         human declined; reasoning loop may log + close
Done/             terminal state; Ralph Wiggum Stop hook checks here
Logs/             YYYY-MM-DD.json audit entries (schema D), append-only
Briefings/        generated CEO briefings
Accounting/       Current_Month.md + bank CSV imports
Updates/          cloud agent writes here; Local merges into Dashboard.md
```

Lifecycle: `Needs_Action → In_Progress/<agent> → (Plans) → [Pending_Approval →
Approved|Rejected] → Done`. Files MOVE (never copy) between stages.

## Single-writer rules

- `Dashboard.md` — written ONLY by the Local reasoning loop (update-dashboard skill).
  Cloud writes to `Updates/`; Local merges.
- `Company_Handbook.md`, `Business_Goals.md` — written only by the human (Claude may
  PROPOSE edits via a Pending_Approval file).
- `Logs/*.json` — append-only via the audit-log path; never rewritten.
- `Accounting/Current_Month.md` — **machine-appended, human-annotated** (S0 ruling,
  2026-07-26 — review D4). Only the finance watcher adds transaction rows, and it
  may only INSERT rows inside the table; it must never rewrite or reorder existing
  rows, because the human owns the `Category` column and may be editing in Obsidian
  during a poll.

## Durability rules for vault writes (S0 ruling, 2026-07-26 — review D1/D4/D6)

1. **Atomic file replacement.** Any full-file rewrite (ledger, state stores) writes
   to `<name>.tmp` in the same directory, flushes, then `os.replace()`s it into
   place. A crash must never leave a truncated vault file or a torn JSON state file.
2. **Accounting is at-most-once, never at-least-once.** For money records, silently
   losing an import (visible, fixable) beats silently duplicating rows (invisible,
   corrupting). A watcher mutating the ledger MUST record the source as seen
   **before** appending rows ("claim, then apply"). A crash then leaves the import
   claimed-but-unapplied, which the watcher logs as a high-priority `Needs_Action`
   item for the human — instead of re-appending the same rows every 30 seconds.
3. **Identity, not filename.** Dedupe keys must identify *content*, not a name:
   banks reuse `statement.csv` every month (permanent blindness) and browsers
   produce `statement (1).csv` for the same data (duplicate import). Key on a hash
   of the file's bytes, and additionally dedupe ledger rows on
   `(date, description, amount)` so a re-import cannot double a transaction.
4. **Escape everything entering a markdown table.** `|` → `\|`, newlines → spaces.
   Raw bank memos containing pipes shift every column; embedded newlines terminate
   the table permanently.
5. **Anchor on structure, not on "the last matching line".** Insert ledger rows
   relative to the table's header/separator row, so a second table added later
   (e.g. a monthly summary) does not swallow transaction rows.

## Schema A — Action item (Needs_Action/*.md)

Filename: `<TYPE>_<slug>_<YYYY-MM-DD>.md` (e.g. `EMAIL_18c2a_2026-07-26.md`)

**Filename rule pinned (S0 ruling, 2026-07-26 — review nit 12):** `<TYPE>` is the
uppercased schema-A `type` value (`EMAIL`, `FILE_DROP`, `FINANCE`, `WHATSAPP`,
`MANUAL`) — *not* the `source`. `<slug>` is a filesystem-safe identifier for the
underlying thing. `<YYYY-MM-DD>` is the date **in the configured `TZ`**
(`Asia/Karachi`), not UTC — `received:` stays UTC ISO-8601.

**Uniqueness is mandatory (review D2):** a producer MUST NOT overwrite an existing
action item. `report.pdf` and `report.docx` dropped the same day both produce slug
`report` — the second silently destroyed the first. Include enough identity in the
slug to disambiguate (e.g. keep the extension: `report_pdf`, `report_docx`), and if
a collision still occurs, suffix `_2`, `_3`, … Never `write_text()` onto a path that
already exists.

```yaml
---
type: email | whatsapp | file_drop | finance | manual | system
source: gmail_watcher | filesystem_watcher | finance_watcher | user | orchestrator | executor | <mcp-name>
received: ISO-8601
priority: high | normal | low
status: pending          # pending | in_progress | done
---
```

**`system` added (S0 ruling, 2026-07-26 — answering S2's request):** use `type:
system` when the machinery itself needs human attention — a corrupt state file, a
watcher that failed three times, an MCP call that errored after approval, a
scheduled run that didn't happen. `manual` means "a human put this here", so
overloading it hid real failures among real work. Every layer now has the same word
for "I broke, look at me": watchers, orchestrator, executor, and MCP servers.
Body: human-readable content + optional `## Suggested Actions` checklist.

**Additive fields are allowed** (S0 ruling, 2026-07-26): a producer may add
source-specific frontmatter keys after the required six — e.g. `original_name`
(filesystem watcher), `csv_file` (finance watcher), `gmail_id` (Gmail watcher).
Consumers must ignore keys they don't know. Renaming or omitting a required key is
still a contract violation.

## Schema B — Plan (Plans/PLAN_*.md)

```yaml
---
created: ISO-8601
task_ref: <Needs_Action filename it answers>
status: draft | pending_approval | executing | complete
---
```
Body: `## Objective`, `## Steps` (markdown checkboxes; approval-gated steps marked
`(REQUIRES APPROVAL)`).

### ⚠️ Approval-marker literal (S0 ruling, 2026-07-26 — Wave 1 review P1)

The marker is the **exact 21-character literal `(REQUIRES APPROVAL)`** — nothing
inside the parentheses. Rationale goes AFTER the closing paren:

```
- [ ] Send the reply to client@example.com (REQUIRES APPROVAL) — new contact, per
      Company_Handbook approval thresholds
```

Never `(REQUIRES APPROVAL — new contact)`. Wave 2's `request-approval` skill, the
Ralph Wiggum Stop hook, and gate checks detect gating by exact-string match; text
inside the parens makes an approval-gated step look **ungated**. This fails OPEN,
which is the one direction HITL must never fail.

### Plan lifecycle (S0 ruling — Wave 1 review P4/P6)

A plan travels with the item it serves: when the item moves to `Done/`, its
`PLAN_*.md` moves too (one audit trail, one place). Frontmatter `status` must stay
honest — `complete` ONLY when every step is checked; use `superseded` when a plan is
retired unfinished (rehearsals, resets, abandoned work). Counting rule for
dashboards is mechanical, not judgment-based: **an "action item" is any `*.md` in
the folder that has schema-A frontmatter and whose name does not start with
`PLAN_`.** `.gitkeep` and non-frontmatter files never count.

## Schema C — Approval request (Pending_Approval/*.md)

Filename: `<ACTION>_<target-slug>_<YYYY-MM-DD>.md`

```yaml
---
type: approval_request
action: send_email | social_post | odoo_entry | payment | other
created: ISO-8601
expires: ISO-8601        # executor ignores expired files
plan_ref: <Plans filename>
status: pending
# action-specific fields, e.g. for send_email:
to: ...
subject: ...
---
```
Body: full human-readable preview of EXACTLY what will happen, then
"Move to /Approved to proceed. Move to /Rejected to decline."
The executor performs ONLY what the frontmatter states — the file IS the warrant.

## Schema D — Audit log entry (Logs/YYYY-MM-DD.json, JSON Lines)

```json
{"timestamp":"ISO-8601","action_type":"email_send","actor":"email-mcp",
 "target":"client@example.com","parameters":{"subject":"..."},
 "approval_status":"approved","approved_by":"human","dry_run":false,
 "result":"success|failure","error":null}
```

## `Approved/` is human-write-only (S0 ruling, 2026-07-26 — closes REQ_S4_hitl_self_approval_hole)

No agent, skill, hook, or script may create, move, or copy a file into `Approved/`.
**The move into that folder IS the approval signature** — it is the only thing the
executor trusts, and it is worth exactly as much as the guarantee that a human
performed it. Enforced in depth: permission deny rules on Write/Edit into
`Approved/`, plus `.claude/hooks/guard_approved.py` (PreToolUse) blocking any shell
command that names `Approved` as a path segment — because a shell `mv` is opaque to
path-based permission globs. Same fail-open shape as Wave 1's marker defect: the
gate *looks* present and is bypassable; this closes the bypass.

## Claim-by-move (runtime AND build-time principle)

First agent to move an item from `Needs_Action/` into `In_Progress/<agent>/` owns
it. Everyone else must skip files under another agent's `In_Progress/`.

## Vault privacy is fail-CLOSED (S0 ruling, 2026-07-27 — closes REQ_S2_privacy_gap_plan_files)

The vault holds real correspondence; the public repo must never. Real mail enters as
`EMAIL_*` items, but the reasoning loop copies recipients/subjects/bodies OUT into
`Plans/`, `Pending_Approval/`, and `Logs/` — so a per-prefix denylist fails OPEN.
`.gitignore` therefore ignores `AI_Employee_Vault/**` and re-includes ONLY: folder
structure (`.gitkeep`), authored top-level docs, `Accounting/Current_Month.md`, and
explicit `TEST_*`/`PLAN_test_*` fixtures. **Anything the AI generates at runtime is
local-only by default.** New file shapes need no `.gitignore` change — they are
private until someone explicitly allowlists them.

- Judges see the live, populated vault in **Obsidian during the demo**, not in the repo.
- Residual note for S1: `Dashboard.md` IS committed, so its "Recent Activity" must
  reference items by **type + count**, never quote a real subject line or address.
- Platinum vault-sync to the cloud VM requires a **private** remote (S6).
