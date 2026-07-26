# REQ from S1: README section for the Wave 1 skills

S0 — drafted per Done law (README.md is your zone). Drop this in wherever the
component sections live.

---

## Agent Skills (the reasoning layer)

Four skills in `.claude/skills/` give the AI Employee its Bronze-tier loop. Claude
Code auto-discovers them; each `description:` carries the phrases that trigger it.

| Skill | Fires when | What it does |
|---|---|---|
| `triage-inbox` | "triage", "process inbox", "check needs action" | Reads every pending item in `Needs_Action/`, checks it against `Company_Handbook.md`, sets priority, and routes it: trivial → `Done/`, actionable → claimed into `In_Progress/local/` and planned, sensitive → escalated to Mustafa personally |
| `plan-task` | chained by `triage-inbox`, or on a filename | Turns one claimed item into `Plans/PLAN_<slug>.md` — 3–7 concrete steps, every step that would send/post/pay/contact anyone marked `(REQUIRES APPROVAL)` |
| `update-dashboard` | after any vault change, or "refresh the dashboard" | Sole writer of `Dashboard.md`; rebuilds status, activity and stats from live folder contents |
| `audit-log` | every move or state change | Appends one schema-D JSON line to `Logs/<date>.json`; append-only, never rewritten |

**The chain:** one "Triage the inbox" runs
`triage-inbox → plan-task → update-dashboard`, with `audit-log` lines throughout.

**What the skills cannot do.** They have no send, post, or pay tools — those do not
exist until the Wave 2 MCP servers land. External actions can only ever appear as
unchecked `(REQUIRES APPROVAL)` steps in a plan. The skills also never delete a file
(`Done/` is the only terminal move) and never edit `Company_Handbook.md` or
`Business_Goals.md` — those are yours alone, and the AI can only propose changes
through `Pending_Approval/`.

**Worked example.** A client email asking for a quote, with a deadline, gets
priority `high` (money + direct request), is claimed into `In_Progress/local/`, and
produces a plan whose send step is approval-gated because the sender is a new
contact — exactly what the Handbook's approval thresholds require. The audit trail
for that run:

```
item_claimed       -> In_Progress/local/TEST_EMAIL_rehearsal_2026-07-26.md
plan_created       -> Plans/PLAN_test_email_rehearsal_2026-07-26.md
dashboard_updated  -> Dashboard.md
```
