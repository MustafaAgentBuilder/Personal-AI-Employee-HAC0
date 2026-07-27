---
name: request-approval
description: Use when a plan step is marked (REQUIRES APPROVAL) — writes a single approval-request file into Pending_Approval/ describing exactly what will happen, then stops for the human
---

# Request Approval

Input: a plan in `Plans/` (or `In_Progress/local/`) containing a step marked with the
exact literal `(REQUIRES APPROVAL)`, plus any draft text a prior skill produced.

Write ONE file to `AI_Employee_Vault/Pending_Approval/<ACTION>_<slug>_<date>.md` with
schema C frontmatter (specs/contracts/vault-folders.md), e.g. for an email:

    ---
    type: approval_request
    action: send_email
    created: <now, ISO-8601 UTC>
    expires: <now + 48h, ISO-8601 UTC>
    plan_ref: <the plan filename>
    status: pending
    to: <recipient>
    subject: <subject>
    ---

    ## What will happen if you approve
    <full, exact preview: the complete email body that will be sent, verbatim —
     no summarising. Mustafa approves what he can SEE.>

    ## To approve
    Move this file to /Approved in Obsidian. To decline, move it to /Rejected.

Rules:
- `action` MUST match a tool the executor knows (`send_email`, `social_post`,
  `odoo_entry`, `payment`). If unsure, do not invent one — escalate as a
  Needs_Action item instead.
- Write into Pending_Approval/ and STOP. NEVER move a file into Approved/ — that
  folder is human-write-only and the move IS the signature (vault-folders.md).
- The preview must be complete and exact. A summary that hides the real content
  defeats the human gate.
- One approval file per action. Log it via audit-log (action_type:
  "approval_requested").
