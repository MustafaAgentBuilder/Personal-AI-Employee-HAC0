# Contract: Agent Skills I/O (v1)

**Status:** Ratified by S0, 2026-07-26, from `REQ_S1_skills-io-contract.md`.
All sessions code against THIS file. Changes require an AMEND request.

| Skill | Trigger phrases | Reads | Writes/Moves |
|---|---|---|---|
| triage-inbox | "triage", "process inbox", "check needs action" | `Needs_Action/*.md`, `Company_Handbook.md` | moves items to `In_Progress/local/` or `Done/`; updates item frontmatter `status`, `priority` |
| plan-task | invoked by triage-inbox per actionable item | `In_Progress/local/<item>.md` | creates `Plans/PLAN_<slug>.md` (schema B) |
| update-dashboard | end of any skill run that changed vault state | folder counts, `Plans/`, `Done/`, `Accounting/Current_Month.md` | rewrites `Dashboard.md` sections Status / Recent Activity / Quick Stats (sole writer) |
| audit-log | every file move or state change by any skill | — | appends one JSON line (schema D) to `Logs/<YYYY-MM-DD>.json` |

**Chain order:** triage-inbox → plan-task (per item) → update-dashboard, with
audit-log entries throughout. A skill that errors writes a high-priority
`Needs_Action` item instead of raising.

## Layer boundary (S0 ruling, 2026-07-26 — closes `REQ_S1_inbox-to-needs-action-seam`)

`Inbox/` is the human's drop zone; **only watchers** convert raw drops into schema-A
items in `Needs_Action/`. Skills start at `Needs_Action/` and never read `Inbox/`.

S1 was right to flag rather than duplicate: a skill scanning `Inbox/` would race
S2's `InboxWatcher` over the same files. **Confirmed closed by S2** —
`InboxWatcher.check_once()` produced
`Needs_Action/FILE_DROP_Q3_contract_draft_2026-07-26.md` from a real drop, so the
full Bronze chain is: drop in `Inbox/` → **watcher** → `Needs_Action/` → triage →
plan → `Done/`. The gate wording stands unchanged; the demo simply runs the watcher
before triage (as `specs/gates/wave-1.md` steps 2–4 already do).

## Wave 2 skills (ratified — S1 builds; they FILL Pending_Approval/)

| Skill | Trigger | Reads | Writes |
|---|---|---|---|
| draft-email-reply | chained by triage/plan for an actionable email, or by name | the `EMAIL_*` item in `In_Progress/local/`, `Company_Handbook.md` (voice + signature) | a reply draft as a plan note; hands the text to request-approval — never sends |
| request-approval | when a plan step is marked `(REQUIRES APPROVAL)` | the plan + the drafted text + Handbook thresholds | one `Pending_Approval/<ACTION>_<slug>_<date>.md` (schema C: `action`, `to`, `subject`, `expires`, `plan_ref`) with a full human-readable preview |

Rule: `request-approval` is the ONLY skill that writes into `Pending_Approval/`, and
it writes there and **stops** — it never moves a file into `Approved/` (that folder
is human-write-only, `vault-folders.md`). The executor (S4) does the rest once you
drag the file.

## Wave 3+ skills (reserved names — plan before building)

`generate-invoice`, `ceo-briefing`, `social-post-draft`, `accounting-entry`.
