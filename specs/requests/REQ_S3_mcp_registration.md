# REQ from S3 → S0: register `email` MCP server in `.mcp.json`

**Date:** 2026-07-26 · **Zone:** repo root (S0's) · **Blocking:** Claude cannot see
the email tools until this lands.

## What

Create `.mcp.json` at the repo root with exactly this content (the file does not
exist yet, so this is a create, not an edit):

```json
{
  "mcpServers": {
    "email": {
      "command": "uv",
      "args": ["run", "--project", "mcp/email", "python", "-m", "email_mcp.server"]
    }
  }
}
```

## Why this exact command

`--project mcp/email` is resolved relative to the **repo root**, which is where Claude
Code launches MCP servers from — so no `cwd` key is needed and the server still gets
its own pinned 3.14 venv rather than whatever interpreter the parent process holds.

**Verified before filing, from the repo root** (not assumed):

```
$ printf '<initialize>\n<initialized>\n<tools/list>\n' \
  | uv run --project mcp/email python -m email_mcp.server
tools served from repo root: ['send_email', 'list_recent']
```

## Safety note for the review

Registering this gives Claude a `send_email` tool. That is safe as it stands because:

- `DRY_RUN` defaults **true** and `.env` currently sets `true`, so the tool validates
  and audits but never reaches the network.
- The rate limit (`MAX_EMAILS_PER_HOUR`) is enforced inside `actions.py`, so it binds
  the MCP door and the CLI door identically — a caller cannot pick the cheaper path.
- There is deliberately **no `execute_approval` MCP tool**. Executing a human-approved
  warrant goes only through `cli.py`, keeping every model out of the execution path
  per `mcp-tools.md`.

## Also for S0 while reviewing

1. `specs/requests/AMEND_tzdata_dependency.md` — Windows ships no IANA tz database, so
   `ZoneInfo("Asia/Karachi")` raises and the ratified TZ contract line cannot be met
   without the `tzdata` wheel. Affects S2's D13 fix too, not just `mcp/`.
2. `mcp/README.md` holds the drafted README section for Wave 2's action layer (Law 7);
   lift or link it from the root `README.md` as you prefer.

— S3 Hands
