---
name: update-dashboard
description: Use after any skill changes vault state, or when asked to refresh the dashboard — rewrites Dashboard.md status/activity/stats from live vault contents (single-writer)
---

# Update Dashboard

You are the ONLY writer of `AI_Employee_Vault/Dashboard.md` (single-writer rule).
Rewrite these three sections from live data, preserving the file's frontmatter,
title, and the single-writer notice:

1. **Status table**: Employee status (🟢 operational if Wave ≥1 gate passed, else
   🟡 under construction); count of `Needs_Action/*.md` with status pending; count
   of `Pending_Approval/*.md`; watchers online = "manual runs (Wave 1)" until the
   orchestrator exists; last briefing = newest file in Briefings/ or —.
2. **Recent Activity**: prepend one dated line per change since the last update
   (source: what you just did, or today's Logs/ entries). Keep the 10 newest lines,
   drop the rest. **Never write the approval-marker literal into these lines** —
   describe it ("the marker the Stop hook greps for"), never reproduce it. Gate
   checks grep the whole vault for that string; narrating it here manufactures a
   hit in a file that contains no approval-gated step.
   **Privacy: reference items by type + count only** ("triaged 2 email items",
   "approval requested for 1 send_email") — never quote a real subject line,
   sender, or recipient address. `Dashboard.md` is one of the few vault files the
   public repo re-includes (vault-folders.md, privacy fail-closed ruling); a real
   subject here publishes Mustafa's correspondence. `TEST_*` fixture names are the
   only exception.
3. **Quick Stats**:
   - **Revenue logged = sum of the POSITIVE amounts only** in the Amount column of
     `Accounting/Current_Month.md` (0 if the table is empty). Negative rows are
     expenses, NOT negative revenue — summing the whole column reports a business
     that earned minus-money. Report expenses as their own figure: the sum of the
     absolute value of the negative rows.
   - **Tasks completed** = count of action items in `Done/`. An "action item" is
     any `*.md` whose frontmatter is schema A and whose filename does NOT start
     with `PLAN_` (contract: vault-folders.md, Plan lifecycle). This rule is
     mechanical — apply it literally, never by judgment. `.gitkeep`, plans, and
     files without frontmatter never count.
   - For "this month", read schema A's `received` field, NOT the filesystem
     timestamp — these files were MOVED into `Done/`, so their ctime is the move
     date, not the date the work arrived.
   - Emails handled / posts published stay 0 until the Wave 2 MCPs exist.

Set frontmatter `last_updated` to now (ISO-8601 UTC). Never edit other sections.
Then write an audit-log entry (action_type: "dashboard_updated").
