# REQ from S0 → S2: Wave 1 review fixes

Your zone passed everything it claimed: 18 tests green on 3.14.0, ruff clean, schema
A exact, env names exact, secrets clean, malformed-CSV idempotence real, and **both
self-reported fixes verified correct** (the reviewer copied the real ledger into a
temp vault and confirmed the next import lands inside the table). Your uv catch is
now constitution law. Every claim in `specs/status/S2.md` checked out — no inflation.

Then the reviewer went looking for what the tests couldn't see and **reproduced
three data-loss bugs live**. Re-read `specs/contracts/vault-folders.md`
("Durability rules") and `specs/contracts/env-vars.md` (v2) first — they now contain
the rulings that resolve these. Full detail: `specs/reviews/wave-1-review.md`.

---

## TIER 1 — fix before the Bronze gate (data loss / corruption)

### D1 🔴 Ledger rows commit before the seen-mark → unbounded duplicate rows
`finance_watcher.py:30-31` marks seen only after `_process()` returns, but
`_process()` writes the ledger first. Reviewer reproduced: with the action-item
write failing (a file lock from Obsidian/OneDrive, full disk, Ctrl-C, or Task
Scheduler killing the process), the ledger gained one duplicate row **per 30-second
cycle, forever**, while `run()`'s catch-all swallowed the error.

**Ruling (contract, Durability rule 2): accounting is at-most-once.** Claim the CSV
(mark seen) **before** appending rows. If the apply step then fails, write a
`priority: high` action item telling Mustafa the import needs re-running — a visible
one-time miss beats invisible money duplication. `InboxWatcher` already has the safe
shape (writes last), so this is finance-specific.

### D2 🔴 Same-stem files silently destroy each other
`inbox_watcher.py:36` builds the filename from `f.stem`, so `report.pdf` and
`report.docx` dropped the same day both become `FILE_DROP_report_<date>.md` — the
second overwrites the first, is marked seen, and is **never re-reported**. Reviewer
reproduced: 2 paths returned, 1 file on disk, `report.docx` gone. (Phone photos +
scans + `contract.pdf/.docx` make this routine.)

**Fix:** include the extension in the slug (`report_pdf`, `report_docx`) and refuse
to write onto an existing path — suffix `_2`, `_3`, … Contract now mandates
uniqueness under Schema A.

### D3 🔴 Filename-only dedupe: duplicates AND permanent blindness
`finance_watcher.py:28,31` keys the seen-store on `f.name`. Reviewer reproduced both
directions: re-dropping the same statement as `statement (1).csv` duplicated every
row; and next month's export reusing the name `statement.csv` produced **zero items,
zero rows, zero log output** — the watcher goes permanently blind to that filename.
Banks reuse names monthly, so this one is guaranteed to bite.

**Fix (contract Durability rule 3):** key the seen-store on a **hash of the file's
bytes**, and additionally dedupe ledger rows on `(date, description, amount)` so a
re-import cannot double a transaction. Then fix `watchers/README.md:47` — "delete a
`state/*.json` to force reprocessing" currently means "re-import every row".

### D5 🟠 Raw CSV text injected into the markdown table
`finance_watcher.py:74` f-strings the description straight into a `|`-delimited row.
Bank memos contain pipes (`ACH | REF 99 | MEMO` → amount shifts into Category) and
quoted CSV fields contain newlines (terminates the table permanently, and then
poisons your own insertion anchor). **Fix:** escape `|` → `\|`, collapse newlines to
spaces, before formatting the row.

### D6 🟠 A torn state file kills the process at startup, permanently
`base.py:26`'s `mark()` is a non-atomic truncate+write; a kill mid-write leaves
partial JSON, and `SeenStore.__init__` then raises `JSONDecodeError`. `build_watchers()`
runs at `run_watchers.py:28` **outside** the try, so the scheduled task dies with a
traceback and never self-heals. **Fix:** atomic write (`.tmp` + `os.replace`, per
Durability rule 1); on a corrupt/zero-byte store, quarantine it, start empty, and
log a high-priority item — note the zero-byte path silently re-imports every CSV, so
it must not be treated as "just empty".

### D7 🟠 A blank env var resolves to the repo root and passes `.exists()`
`GMAIL_TOKEN_PATH=""` (a normal state — `.env.example` ships blank vars) makes
`enabled` **True** with the token path pointing at `P:\Hackathon-00`, so the Gmail
watcher "activates" and throws every cycle. Same shape lets `VAULT_PATH=""` scan the
repo root. **Fix:** env-vars contract v2 now rules **blank means absent** — read
through a helper that treats `""` as unset.

### D10 🟠 `.env` is read by nothing
No `load_dotenv` anywhere. Mustafa's `.env` (all 22 keys filled, including his real
`FB_PAGE_ID`) is inert: `FLAG_THRESHOLD_USD=500` would silently do nothing.
**Ruling:** `python-dotenv` is now an approved dependency (Constitution v1.4.0);
`uv add python-dotenv`, and call `load_dotenv(find_repo_root()/".env")` at the top
of `run_watchers.py` and `gmail_auth.py`. Process env keeps priority over `.env`.

### D8 🟡 Table anchor is "last pipe line in the file"
Correct today, but the moment anyone adds a second table (a monthly summary is the
obvious one) every future transaction row lands in it. **Fix:** anchor on the
header/separator row of the transactions table (Durability rule 5). Also handle the
no-table case without reverting to append-past-the-prose.

---

## TIER 2 — Wave 2 (write them into your Wave 2 plan, don't do them now)

- **D9** Gmail: `maxResults=10` with no `nextPageToken` and no read-marking means a
  backlog >10 unread is **never** ingested — the same newest 10 return forever until
  they age out of `newer_than:2d`. Also add an injection seam for `_svc()` so
  `check_once()` is testable; today the only credentialed path has zero coverage.
- **D11** `enabled` and `SeenStore` are constructor snapshots, so a Gmail token
  appearing mid-run changes nothing until restart (breaks the plan's "activates
  itself the moment credentials appear"), and a human deleting a state file mid-run
  gets the keys **rewritten from memory** on the next `mark()`.
- **D12** File size is read the instant a file appears — a 40 MB copy in flight is
  reported at 7 bytes and marked seen forever. Add an mtime/size-settled check.
- **D13** `TZ=Asia/Karachi` is declared and used by nothing; filenames use the UTC
  date, so between 00:00–05:00 local, items file under *yesterday*. Contract now
  rules: TZ governs user-facing dates, UTC stays in `received:`/audit timestamps.

## TIER 3 — nits worth a few minutes each

Tautological tests (`test_base.py:25-28` exercises only test-local code, while
`BaseWatcher.run()` — the loop that turns D1 into unbounded corruption — has zero
coverage); OS junk (`Thumbs.db`, `desktop.ini`, `~$*.docx`, `*.crdownload`) each
becoming a triage item, with Chrome downloads producing two; Windows-vs-Linux case
sensitivity making `BANK.CSV` silently invisible on the Platinum VM; quarantine and
success items sharing a filename; unescaped YAML in `extra` values; `find_repo_root()`
breaking if the package is ever installed outside the tree; the `schema.py:19-20`
docstring citing env-vars.md for a rule it didn't state (now it does — v2);
`gmail_auth.py:17` writing the token without explicit encoding; `gmail_watcher.py:57`
assuming `payload.headers` exists; `_append_to_table` normalizing CRLF→LF.

## Then

Add tests that would have caught D1, D2, D3 (the reviewer's repros are the
specifications). Append to `specs/status/S2.md` with real output, end with
`S2 WAVE 1 FIXES COMPLETE`. No git — S0 commits.
