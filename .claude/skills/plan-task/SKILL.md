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
    - [ ] <concrete step> (REQUIRES APPROVAL)   ← mark EVERY step that would send,
                                                   post, pay, or contact anyone
    - [ ] Move this task to Done and log completion

Rules: steps must be doable with today's tools — vault reads/writes are doable;
external actions (send/post/pay) exist only as (REQUIRES APPROVAL) steps and stay
unchecked until Wave 2 gives us MCPs + the request-approval skill. 3–7 steps.
Consult Business_Goals.md so plans serve stated goals. End by writing an audit-log
entry (action_type: "plan_created", target: the plan filename).
