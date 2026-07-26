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

## Schema A — Action item (Needs_Action/*.md)

Filename: `<SOURCE>_<id-or-slug>_<YYYY-MM-DD>.md` (e.g. `EMAIL_18c2a_2026-07-26.md`)

```yaml
---
type: email | whatsapp | file_drop | finance | manual
source: gmail_watcher | filesystem_watcher | finance_watcher | user
received: ISO-8601
priority: high | normal | low
status: pending          # pending | in_progress | done
---
```
Body: human-readable content + optional `## Suggested Actions` checklist.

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

## Claim-by-move (runtime AND build-time principle)

First agent to move an item from `Needs_Action/` into `In_Progress/<agent>/` owns
it. Everyone else must skip files under another agent's `In_Progress/`.
