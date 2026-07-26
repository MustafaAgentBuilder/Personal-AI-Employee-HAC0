---
name: triage-inbox
description: Use when asked to triage, process, or check the inbox — works the Needs_Action queue (not the raw Inbox/ folder — watchers own that), classifying each pending vault action item, setting priority, routing it onward, and keeping the audit trail
---

# Triage Inbox

Work through every `.md` file in `AI_Employee_Vault/Needs_Action/` whose
frontmatter has `status: pending`, in filename order. Skip files under any
`In_Progress/<agent>/` — they belong to another agent (claim-by-move rule).

Per item:
1. Read frontmatter + body (schema A — specs/contracts/vault-folders.md).
2. Read `AI_Employee_Vault/Company_Handbook.md` (voice, thresholds, hard rules).
3. Classify, then act:
   - **trivial** (pure FYI, nothing to do): set `status: done`, move the file to
     `Done/`, write an audit-log entry (action_type: "triage_done").
   - **actionable** (someone expects something): set `priority` — high = money,
     deadlines < 48h, direct client requests; normal = routine work; low =
     newsletters, FYI-plus. Set `status: in_progress`, MOVE the file to
     `In_Progress/local/`, then run the plan-task skill for it.
   - **sensitive** (Handbook hard-rule zone — emotional, legal, medical,
     financial edge cases): do NOT plan actions. Set `priority: high`, move to
     `In_Progress/local/`, create a plan whose only step is "Mustafa handles this
     personally (REQUIRES APPROVAL)".
4. After ALL items: run update-dashboard.

**One move = one audit line.** Every single file move and every frontmatter status
change gets its own audit-log entry, written immediately after the move — never
batch several moves under one line, and never move a file you have not logged. The
log is the only record that the move happened; a missing line is an untraceable
action. When a task ends, its `PLAN_*.md` travels with it into `Done/` (contract:
vault-folders.md, Plan lifecycle) — that is a second move, so it gets a second line.

Hard limits: never send/post/pay anything (no such tools exist in this skill);
never delete files — Done/ is the only terminal move; never edit
Company_Handbook.md or Business_Goals.md; if anything is malformed (missing
frontmatter), move it to Needs_Action/ with a `MALFORMED_` filename prefix, add
frontmatter `status: pending`, `priority: high`, and note the problem in the body.
