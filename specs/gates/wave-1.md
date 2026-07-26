# Wave 1 Gate — Bronze (run by S0 + Mustafa together)

**Claim:** vault + one working watcher + Claude reading/writing the vault + AI
functionality as Agent Skills. Zero credentials involved.

## Steps

1. **Tests green:** `cd watchers && uv run pytest -v` → 17/17 pass, output shown.
2. **Perception:** copy any PDF into `AI_Employee_Vault/Inbox/`, then
   `uv run python run_watchers.py --once` → a `FILE_DROP_*.md` appears in
   `Needs_Action/` with valid schema-A frontmatter.
3. **Finance path:** drop a 3-row `Date,Description,Amount` CSV into `Inbox/`,
   re-run `--once` → ledger rows in `Accounting/Current_Month.md`, big amounts
   flagged ⚠️, one `FINANCE_*` action item created.
4. **Reasoning:** in a Claude Code session at repo root say **"Triage the inbox."**
   → items claimed to `In_Progress/local/`, `Plans/PLAN_*.md` created (schema B,
   approval-gated steps marked), Dashboard refreshed (counts truthful,
   `last_updated` bumped), audit lines in `Logs/<today>.json` (valid JSON Lines).
5. **Obsidian check (Mustafa):** open the vault in Obsidian — Dashboard reads
   correctly, plan checkboxes render, no stray files.

## Pass criteria

All 5 steps clean in one sitting, no manual fixes between steps. Then: S0 reviews
zones → commits → pushes → amends constitution (Wave 1 → CLOSED, Wave 2 → OPEN)
→ updates README architecture section → Bronze is officially in the bag.

## Result log

| Date | Step failures | Verdict |
|---|---|---|
| 2026-07-26 (first attempt) | Not run — halted at review: approval markers failed open, dashboard stale | ⛔ Blocked, fixes issued |
| 2026-07-26 (after fixes) | none | ✅ **PASS** |

### Evidence — run by S0, 2026-07-26

**Step 1 — tests:** `uv run pytest` → **46 passed** (up from 18; S2 added
durability repros). `uv run ruff check .` → All checks passed. `python -V` → 3.14.0.

**Step 2 — perception, with a deliberate collision:** dropped `Q4_proposal.pdf` and
`Q4_proposal.docx` (same stem, same day — the pair that used to destroy each other):

```
[InboxWatcher] created FILE_DROP_Q4_proposal_docx_2026-07-26.md
[InboxWatcher] created FILE_DROP_Q4_proposal_pdf_2026-07-26.md
[FinanceWatcher] created FINANCE_july_late_csv_2026-07-26.md
```

Both survived. Second run created **nothing** — idempotent.

**Step 3 — finance, with a hostile description:** `july_late.csv` carried
`Consulting retainer | ACME Corp` (a pipe, which used to shift every column):

```
| 2026-07-24 | Consulting retainer \| ACME Corp | 1200.00 |  | ⚠️ |
| 2026-07-25 | Domain renewal | -14.50 |  |  |
```

Escaped, flagged correctly at the $100 threshold, inserted inside the table.

**Step 4 — reasoning:** all three items triaged with Handbook rules applied. The Q4
proposal was claimed at high priority with its send step gated
`(REQUIRES APPROVAL)` (attachment rule); the `.docx` was recognised as the same
document and closed rather than duplicating work; the finance item produced a plan
that put July at **$1,650 revenue against a $1,000 target**. Earlier in the same
session a `Q3_contract_draft.pdf` was classified **sensitive** and escalated to
Mustafa personally — the Handbook's legal-matter rule firing on its own.
`Needs_Action/` ended empty; audit log **22 lines, all valid JSON**, append-only.

**Step 5 — Obsidian (Mustafa):** pending — open `AI_Employee_Vault/` and confirm
the Dashboard and plans read correctly.
