# Watchers — the perception layer (S2 Sentinel)

Watchers read the outside world and write schema-A action items into the Obsidian
vault. **They never send, post, or delete anything** — every outbound action belongs
to an MCP server behind human approval.

## Quick start

```powershell
cd watchers
uv sync
uv run pytest                             # 18 tests
uv run python run_watchers.py --once      # single pass, prints what it created
uv run python run_watchers.py             # poll loop (default 30s)
```

`--interval N` changes the poll period. S4's orchestrator adopts this entry point in
Wave 2.

## The three watchers

| Watcher | Reads | Writes | Notes |
|---|---|---|---|
| `InboxWatcher` | `Inbox/*` except `.md`/`.csv` | one `FILE_DROP_*.md` per file | original stays in Inbox; the reasoning loop decides its fate |
| `FinanceWatcher` | `Inbox/*.csv` with columns `Date,Description,Amount` | ledger rows in `Accounting/Current_Month.md` + one `FINANCE_*.md` summary | flags amounts above `FLAG_THRESHOLD_USD` (default 100); a malformed CSV produces a `priority: high` quarantine item instead of crashing |
| `GmailWatcher` | Gmail unread, last 2 days | one `EMAIL_*.md` per message | **dormant** (`enabled=False`) until the OAuth token exists |

Every watcher implements `check_once() -> list[Path]`, so each is unit-testable
without a daemon, a clock, or the network.

## Activating Gmail (Wave 2)

Gmail stays dormant and logs one line per run until a token exists. To activate:

```powershell
cd watchers
uv run python -m ai_watchers.gmail_auth   # opens a browser, writes the token
```

Needs `secrets/gmail_oauth_client.json` first — see `docs/credentials-setup.md`.
Scope is `gmail.readonly`: the watcher can read mail, never send it.

## Idempotency

Each watcher keeps a JSON seen-set in `watchers/state/` (gitignored), so a file or
message is reported exactly once no matter how often the loop runs. Delete a
`state/*.json` file to force reprocessing.

## Layout

```
watchers/
├── run_watchers.py              entry point (--once / --interval)
├── src/ai_watchers/
│   ├── schema.py                ONLY writer of schema A + env-path resolution
│   ├── base.py                  BaseWatcher ABC + SeenStore
│   ├── inbox_watcher.py
│   ├── finance_watcher.py
│   ├── gmail_watcher.py         dormant until token
│   └── gmail_auth.py            one-time OAuth bootstrap
├── tests/                       18 tests, no network, no credentials
└── state/                       seen-sets (gitignored)
```

Schema A lives in exactly one place (`schema.py`) so a contract change is a one-file
edit. `*_PATH` env vars resolve against the **repo root**, not the CWD — watchers run
from `watchers/` but secrets live at `<repo>/secrets/`.
