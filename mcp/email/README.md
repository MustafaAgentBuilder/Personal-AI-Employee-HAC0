# email-mcp

The only place an email can leave this machine. Two front doors — `server.py` (MCP,
for Claude) and `cli.py` (for the orchestrator) — over one `actions.py`, so DRY_RUN,
the hourly rate limit and the audit line cannot be bypassed. See `../README.md`.
