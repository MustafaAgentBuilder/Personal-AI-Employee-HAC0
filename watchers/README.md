# Watchers — the perception layer (S2 Sentinel)

Watchers read the outside world and write schema-A action items into the Obsidian
vault. **They never send, post, or delete anything** — every outbound action belongs
to an MCP server behind human approval.

## Quick start

```powershell
cd watchers
uv sync
uv run pytest                             # 46 tests
uv run python run_watchers.py --once      # single pass, prints what it created
uv run python run_watchers.py             # poll loop (default 30s)
```

Configuration comes from the repo-root `.env` (loaded automatically; the process
environment wins over it). A blank value counts as unset, not as `""`.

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

## Idempotency & durability

Each watcher keeps a JSON seen-set in `watchers/state/` (gitignored), so a file or
message is reported exactly once no matter how often the loop runs.

- **Finance keys on a SHA-256 of the CSV's bytes**, not its filename. Banks reuse
  `statement.csv` every month (filename keying went permanently blind to it) and
  browsers emit `statement (1).csv` for identical data (filename keying imported it
  twice).
- **Ledger rows are additionally deduped on `(date, description, amount)`**, so
  overlapping exports cannot double a transaction even across different files.
- **Accounting is at-most-once.** The CSV is marked seen *before* rows are written.
  If the ledger write then fails, you get a `priority: high` action item saying the
  import needs re-running — a visible one-time miss instead of a duplicate row added
  every 30 seconds.
- **State writes are atomic** (`.tmp` + `os.replace`). A torn or zero-byte state file
  is quarantined to `*.corrupt`, the watcher restarts with an empty memory, and a
  `priority: high` item explains what to expect. It never crashes the scheduled task.

> ⚠️ **Do not delete `state/*.json` to "force reprocessing".** That clears the
> content hashes, so every CSV in `Inbox/` is re-imported. Row-level dedupe will
> absorb transactions already in the ledger, but you will get a fresh action item per
> CSV. To genuinely re-import one statement, delete the matching rows from
> `Accounting/Current_Month.md` first.

## Layout

```
watchers/
├── run_watchers.py              entry point (--once / --interval)
├── src/ai_watchers/
│   ├── schema.py                ONLY writer of schema A + env/path/table helpers
│   ├── base.py                  BaseWatcher (incl. write_item) + SeenStore
│   ├── inbox_watcher.py
│   ├── finance_watcher.py
│   ├── gmail_watcher.py         dormant until token
│   └── gmail_auth.py            one-time OAuth bootstrap
├── tests/                       46 tests, no network, no credentials
│   └── test_durability.py       repros for the Wave 1 review's data-loss findings
└── state/                       seen-sets (gitignored)
```

Schema A lives in exactly one place (`schema.py`) so a contract change is a one-file
edit, and **every** action item is written through `BaseWatcher.write_item()`, so the
"never overwrite an existing item" rule holds for all producers rather than per call
site. `*_PATH` env vars resolve against the **repo root**, not the CWD — watchers run
from `watchers/` but secrets live at `<repo>/secrets/`.
