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
   drop the rest.
3. **Quick Stats**: Revenue logged = sum of the Amount column in
   `Accounting/Current_Month.md` (0 if table empty); counts of files in Done/
   created this month for "Tasks completed" — count action items only, NOT the
   `PLAN_*.md` files that accompany them, or every task double-counts;
   emails/posts stay 0 until MCPs exist.

Set frontmatter `last_updated` to now (ISO-8601 UTC). Never edit other sections.
Then write an audit-log entry (action_type: "dashboard_updated").
