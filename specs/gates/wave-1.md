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
| _pending_ | | |
