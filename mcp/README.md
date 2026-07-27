# `mcp/` — the action layer (Wave 2, Silver)

Where the AI employee is allowed to *do* things. Perception is `watchers/`, memory is
the vault, reasoning is Claude — this is the hands, and the hands are deliberately
dumb: they never decide **whether** to act, only how to carry out an instruction that
already exists.

## Layout

```
mcp/
  _shared/         vaultio — one implementation of vault I/O, imported by everything
  email/           email-mcp: the only place an email can leave this machine
```

## Two front doors, one implementation

```
mcp/email/src/email_mcp/
    actions.py    the ONLY place the real work lives (DRY_RUN, rate limit, audit)
    server.py     MCP server (FastMCP) — the door CLAUDE uses, for drafting/listing
    cli.py        the door the ORCHESTRATOR uses, for executing an approved warrant
    send_auth.py  one-time OAuth consent for the send scope
```

Both doors call the same `actions.send_email`, so `DRY_RUN`, the hourly rate limit and
the audit line cannot be dodged by choosing a different entrance.

**Why execution is a CLI and not an MCP tool.** The approval file *is* the warrant: a
human read it and moved it into `Approved/`. Replaying that through an LLM would put a
reasoning step between "human approved X" and "X happens" — the one seam in this
system where a model must not improvise. The CLI parses the file and calls the
function. There is no `execute_approval` MCP tool, on purpose.

## Safety properties (what the tests actually pin)

| Property | How it is enforced |
|---|---|
| `DRY_RUN=true` never touches the network | `_gmail_send` is the single network seam; the dry-run test fails if it is called |
| Rate limit survives a restart | counted from the audit log, not an in-memory counter — a crashed-and-relaunched executor gets no fresh quota |
| A refusal is visible | refusals log `result: "failure"` with the reason; a rate-limit stop recorded as "success" would hide the limit in the trail that exists to prove it |
| Expired approval cannot act | `cli.py` re-validates `expires` itself and refuses with exit 2 — it never trusts the caller |
| Recipient cannot drift | `to` is read **only** from frontmatter, never inferred from the body |
| A refused warrant is not logged as authorised | those lines carry `approval_status: "invalid"`, not `"approved"` |

## Running it

```powershell
# tests — note --directory, not --project: --project picks the venv but leaves the
# cwd at the repo root, so pytest collects the wrong tree and errors on collection
uv run --directory mcp/_shared pytest -q    # 6 passed
uv run --directory mcp/email   pytest -q    # 18 passed

# one-time send consent (Mustafa runs this with S0 at the Silver gate)
uv run --project mcp/email python -m email_mcp.send_auth

# execute one warrant (honours DRY_RUN from .env)
uv run --project mcp/email python -m email_mcp.cli execute --approval-file <path>
```

Exit codes S4 codes against: `0` executed (sent or dry-run) · `1` transport failure,
the warrant was good and the send did not land · `2` refused, re-running will not help.

Machine-readable JSON goes to **stdout**; warnings and diagnostics go to **stderr**, so
`... | json.load` is safe.

## Timezone

`TZ` (`Asia/Karachi`) governs user-facing dates, including which day's log file a
line lands in. Windows ships no IANA tz database, so this needs the `tzdata` wheel
(approved in Constitution v1.6.0 and declared by `vaultio`) — verified live:

```
_local_now  : 2026-07-26T23:05:22+05:00      offset 5:00:00
UTC         : 2026-07-26T18:05:22+00:00
```

If a venv is ever unsynced the code falls back to UTC and **warns once** rather than
dating files wrongly in silence.

## Not built yet (Wave 3)

`facebook-mcp` (Page **AI.Mustafa** + Instagram), `odoo-mcp`, LinkedIn — same
three-file shape, reusing `vaultio`, which is why `_shared/` came first.
