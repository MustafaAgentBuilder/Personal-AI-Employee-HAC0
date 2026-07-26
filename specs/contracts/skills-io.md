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

## Wave 2+ skills (reserved names — plan before building)

`draft-email-reply`, `request-approval`, `generate-invoice`, `ceo-briefing`,
`social-post-draft`, `accounting-entry`. Each gets a row here when its plan lands.
