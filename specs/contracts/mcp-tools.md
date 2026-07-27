# Contract: MCP Tools (v1 — Wave 2 draft by S0, S3 ratifies before building)

**Status:** Drafted by S0, 2026-07-26. S3 reviews and files an AMEND request if any
signature is wrong; S4's `approval_executor.py` codes against THIS file.

## Execution interface — how the executor reaches a tool (S0 ruling, Wave 2)

Every MCP package ships **two front doors over one implementation**:

```
mcp/<name>/src/<name>_mcp/
    actions.py   ← the ONLY place the real work lives (DRY_RUN, rate limit, audit)
    server.py    ← MCP server (FastMCP) — the door CLAUDE uses, for drafting/listing
    cli.py       ← `python -m <name>_mcp.cli execute --approval-file <path>`
                   the door the ORCHESTRATOR uses, for executing an approved warrant
```

**Why a CLI and not MCP for execution:** the approval file *is* the warrant, and the
human already approved exactly what it says. Replaying it through an LLM would put a
reasoning step between "human approved X" and "X happens" — the one place in this
system where a model must not improvise. The executor parses schema C and calls the
function. No model in the execution path.

CLI contract (identical for every MCP package):
- `execute --approval-file <path>` → prints one JSON object to stdout (the same dict
  the MCP tool returns).
- **Exit-code taxonomy (ratified by S0, 2026-07-26, from S3's proposal):**
  `0` = executed successfully · `2` = **terminal refusal** (expired/invalid warrant,
  wrong action type, rate limit) — the executor escalates to `Needs_Action/` and
  never retries · `1` = **retryable transport failure** (network, 5xx) — the
  executor may retry with backoff, except payments, which are never retried.
- It re-validates the warrant itself (expiry, required fields, action type) and
  refuses rather than trusting the caller.

**One warrant parser (S0 ruling, 2026-07-27 — from REQ_S4_vaultio_shared_helpers):**
schema-C frontmatter is parsed by exactly one function, `vaultio.core.parse_frontmatter`,
imported by every door (executor + each MCP CLI). It is BOM-tolerant
(`text.lstrip("﻿")`) because this vault is Windows-native and Obsidian-edited.
A warrant is parsed twice on the way to a send — validate, then execute — and if the
two parsers disagree (e.g. one strips a BOM, one does not), there is a class of file
one door accepts and the other refuses. On the authorisation seam that is a security
bug. New MCP packages import this parser; they never copy it.

**Rate-limit counting (S0 ruling, 2026-07-26):** only **non-dry-run successes**
count toward `MAX_EMAILS_PER_HOUR` / `MAX_POSTS_PER_DAY`. Rationale: dry runs send
nothing, and letting them consume quota means a testing session can starve the one
real approved send at the gate — a refusal that *looks* like safety but is just
noise. (S3: one-line filter in `vaultio.count_recent_actions` + test.)

**Shared vault I/O:** `mcp/_shared/` holds `vaultio` — repo-root resolution, atomic
writes, audit-log append, and rate-limit counting — so email/facebook/odoo and the
orchestrator all write the vault identically. S3 owns it; S4 depends on it by path.

## Universal rules (every server, no exceptions)

1. **DRY_RUN**: every tool reads `DRY_RUN` (default `true`). When true it validates
   inputs, writes the audit line with `"dry_run": true`, and returns
   `{"status": "dry_run", "would_have": {...}}` — never touching the network.
2. **Audit**: every call appends exactly one schema-D JSON line to
   `AI_Employee_Vault/Logs/<YYYY-MM-DD>.json` (see `vault-folders.md`), including
   failures (`"result": "failure"`, `"error": "<message>"`).
3. **Rate limits**: enforced server-side from env (`MAX_EMAILS_PER_HOUR=10`,
   `MAX_POSTS_PER_DAY=3`), counted from the audit log. Exceeding = refuse, don't queue.
4. **Secrets**: read from the `*_PATH` files named in `.env.example`. Never log,
   echo, or return a token; never write one into the vault.
5. **No autonomy**: these servers are dumb hands. They never decide *whether* to act
   — `approval_executor.py` calls them only for a file the human moved to `Approved/`.

## `email-mcp` (Wave 2, S3)

| Tool | Args | Returns |
|---|---|---|
| `send_email` | `to: str`, `subject: str`, `body: str`, `attachment_path: str \| None` | `{status, message_id, dry_run}` |
| `list_recent` | `query: str = "is:unread"`, `max_results: int = 10` | `[{id, from, subject, snippet}]` |

Uses `GMAIL_SEND_TOKEN_PATH` (send scope) — deliberately a different token file from
the watcher's read-only `GMAIL_TOKEN_PATH`, so the Platinum cloud agent can hold read
access while send stays local-only. Rejects any `to` not present in the approval
file's frontmatter (defence in depth against a mis-parsed warrant).

## `facebook-mcp` (Wave 3, S3) — Page **AI.Mustafa**

| Tool | Args | Returns |
|---|---|---|
| `post_to_page` | `message: str`, `link: str \| None` | `{status, post_id, dry_run}` |
| `post_to_instagram` | `caption: str`, `image_path: str` | `{status, media_id, dry_run}` |
| `page_summary` | `days: int = 7` | `{posts: [{id, message, likes, comments, reach}]}` |

Reads `FB_PAGE_ID` + `FB_PAGE_ACCESS_TOKEN_PATH` (permanent Page token, already
obtained). Instagram publishing requires the professional IG account linked to the
Page and uses the two-step create-container → publish flow.

## `odoo-mcp` (Wave 3, S5 spec / S3 build)

| Tool | Args | Returns |
|---|---|---|
| `create_invoice` | `customer: str`, `lines: [{description, qty, unit_price}]`, `due_date: str` | `{status, invoice_id, total, dry_run}` |
| `list_invoices` | `state: str = "open"`, `since: str \| None` | `[{id, customer, total, state, due_date}]` |
| `weekly_numbers` | `week_start: str` | `{revenue, invoices_sent, invoices_paid, expenses}` |

JSON-RPC against `ODOO_URL` with `ODOO_DB` / `ODOO_USER` / `ODOO_API_KEY_PATH`.
Posting an invoice (making it official) always requires approval; drafting doesn't.

## Naming law

Tool names are `snake_case` verbs. Adding a tool = update this file first (S3 files
the request), then implement — so S4's executor never guesses a name.
