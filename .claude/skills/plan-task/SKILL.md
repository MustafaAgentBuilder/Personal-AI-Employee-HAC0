---
name: plan-task
description: Use to turn one claimed action item (in In_Progress/local/) into a concrete step-by-step plan file with checkboxes — called by triage-inbox or directly with a filename
---

# Plan Task

Input: one item file in `AI_Employee_Vault/In_Progress/local/`.
Output: `AI_Employee_Vault/Plans/PLAN_<slug>.md` where <slug> is the item filename
without `.md`, lowercased (EMAIL_abc_2026-07-26.md → PLAN_email_abc_2026-07-26.md).

Write schema B exactly:

    ---
    created: <now, ISO-8601 UTC>
    task_ref: <item filename>
    status: draft
    ---

    ## Objective
    <one sentence: the outcome the sender/owner actually wants>

    ## Steps
    - [ ] <concrete step>
    - [ ] <concrete step> (REQUIRES APPROVAL) — <why, AFTER the closing paren>
    - [ ] Move this task to Done and log completion

## ⚠️ The approval marker is an exact literal

Mark EVERY step that would send, post, pay, or contact anyone with the exact
21-character string `(REQUIRES APPROVAL)` — **nothing inside the parentheses**.
Rationale goes AFTER the closing paren:

    - [ ] Send the reply to client@example.com (REQUIRES APPROVAL) — new contact,
          per Company_Handbook approval thresholds

Never write `(REQUIRES APPROVAL — new contact)`. Wave 2's request-approval skill,
the Ralph Wiggum Stop hook, and the gate checks all detect gating by exact-string
match, so text inside the parens makes a gated step scan as **ungated**. That fails
OPEN — the one direction HITL must never fail. Self-check before you finish:
`grep -F "(REQUIRES APPROVAL)"` on the plan you just wrote must return every gated
step you intended.

Rules: steps must be doable with today's tools — vault reads/writes are doable;
external actions (send/post/pay) exist only as (REQUIRES APPROVAL) steps and stay
unchecked until Wave 2 gives us MCPs + the request-approval skill. 3–7 steps.
Draft text a human must approve before it goes out belongs in `Pending_Approval/`
(schema C), never in `Plans/` — `Plans/` holds the plan, not the payload.
Consult Business_Goals.md so plans serve stated goals. End by writing an audit-log
entry (action_type: "plan_created", target: the plan filename).
