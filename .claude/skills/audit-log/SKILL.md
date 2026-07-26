---
name: audit-log
description: Use whenever any skill moves a file or changes state — appends one schema-D JSON line to today's log file; append-only, never rewrite
---

# Audit Log

Append EXACTLY one line to `AI_Employee_Vault/Logs/<YYYY-MM-DD>.json` (UTC date;
create the file if missing; NEVER rewrite or delete existing lines):

    {"timestamp":"<ISO-8601 UTC>","action_type":"<snake_case_event>",
     "actor":"claude_code","target":"<file or entity>","parameters":{},
     "approval_status":"n/a","approved_by":"n/a","dry_run":true,
     "result":"success","error":null}

(one line, no pretty-printing). action_type vocabulary so far: triage_done,
item_claimed, plan_created, dashboard_updated, malformed_quarantined. Extend the
vocabulary freely but keep snake_case. approval_status/approved_by become
meaningful in Wave 2 (HITL); until then "n/a". dry_run is true until an MCP
performs a real action.
