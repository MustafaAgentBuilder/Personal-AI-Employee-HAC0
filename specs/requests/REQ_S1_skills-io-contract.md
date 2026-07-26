# REQ from S1: ratify skills-io contract v1

S0 — please copy the section below to specs/contracts/skills-io.md.

## Contract: Agent Skills I/O (v1)

| Skill | Trigger phrases | Reads | Writes/Moves |
|---|---|---|---|
| triage-inbox | "triage", "process inbox", "check needs action" | Needs_Action/*.md, Company_Handbook.md | moves items to In_Progress/local/ or Done/; updates item frontmatter `status`, `priority` |
| plan-task | invoked by triage-inbox per actionable item | In_Progress/local/<item>.md | creates Plans/PLAN_<slug>.md (schema B) |
| update-dashboard | end of any skill run that changed vault state | folder counts, Plans/, Done/, Accounting/Current_Month.md | rewrites Dashboard.md sections Status / Recent Activity / Quick Stats |
| audit-log | every file move or state change by any skill | — | appends one JSON line (schema D) to Logs/<YYYY-MM-DD>.json |

Rules: skills chain in this order: triage-inbox → plan-task (per item) →
update-dashboard → audit-log entries throughout. A skill that errors writes a
high-priority Needs_Action item instead of raising.
