# Wave 1 (Bronze) — S0 Review Findings

**Reviewed:** 2026-07-26 by S0 (integrator) with two independent adversarial
reviewers, one per zone. **Verdict: both zones are solid work — accepted with fixes.**

Independent verification by S0: `uv run pytest` → **18 passed**, `uv run python -V`
→ **3.14.0**, secret sweep across vault/code/skills → **clean**, `.env` and
`secrets/` confirmed git-ignored.

---

## S1 Librarian — findings to fix

Spec fidelity was excellent: three of four `SKILL.md` files are byte-identical to
`specs/sessions/S1.md`, and `update-dashboard` contains exactly the one deviation S1
declared. Zero zone violations, zero secrets, valid JSON Lines, clean schema
compliance. The following must still be fixed.

### P1 — 🔴 CRITICAL: approval marker fails open

Both produced plans write the marker with the reason INSIDE the parentheses:

```
(REQUIRES APPROVAL — new contact, per Company_Handbook approval thresholds)
```

`grep -F "(REQUIRES APPROVAL)"` over the whole vault returns **zero hits**. Wave 2's
`request-approval` skill, the Ralph Wiggum Stop hook, and gate checks detect gating
by exact-string match — so an approval-gated send currently looks **ungated**. This
fails OPEN, the one direction HITL must never fail.

**Fix:** contract now rules the literal is exactly `(REQUIRES APPROVAL)` with the
rationale after the closing paren (`specs/contracts/vault-folders.md`, Schema B).
Update `plan-task/SKILL.md` to state this explicitly, and repair both existing plan
files (`Plans/PLAN_test_email_rehearsal_*.md`, `Done/PLAN_test_email_fixture_*.md`).

### P2 — 🟠 Revenue math is wrong and now live

`update-dashboard/SKILL.md`: *"Revenue logged = sum of the Amount column"*. The
ledger now holds `450.00, -9.99, -899.00` → the next refresh prints
**`Revenue logged: $-458.99`**. Revenue is **credit rows only** (positive amounts);
the negative rows are expenses. **Fix:** revenue = sum of positive amounts; add
`Expenses` as a separate figure if useful. (My spec wording caused this — sorry.)

### P3 — 🟡 Dashboard is stale

`last_updated 14:44:50Z` predates S2's watcher run, so it claims 0 items pending
while `Needs_Action/` holds 2, and `$0` revenue against a populated ledger.
**Fix:** re-run `update-dashboard` (after P2) so the gate demo shows truth. Root
cause worth noting: nothing re-triggers the dashboard when the vault changes from
*outside* a skill run — Wave 2's orchestrator (S4) closes that loop.

### P4 — 🟡 Make the counting rule mechanical

"Count action items only, not `PLAN_*.md`" is judgment-based, so the number can vary
between runs (`Done/` also contains `.gitkeep`). Contract now defines it
mechanically: **an action item is any `*.md` with schema-A frontmatter whose name
does not start with `PLAN_`.** Update the skill to use that wording.

### P5 — 🟡 One file move went unlogged

The rehearsal reset moved two files into `Done/` but `Logs/2026-07-26.json` records
only one. `skills-io.md` requires an audit line per move. **Fix:** add the missing
line (append-only — don't rewrite history) and tighten the skill so every move logs.

### P6 — 🟡 False completion record

`Done/PLAN_test_email_fixture_2026-07-26.md` has `status: complete` while all five
steps are unchecked, including a never-executed approval-gated send. `Done/` is what
the Stop hook reads, so honesty there is load-bearing. Contract now allows
`status: superseded` for retired-unfinished plans. **Fix:** set that file to
`superseded`.

### P7 — 🟢 Description conflicts with the ratified layer ruling

`triage-inbox`'s description says "triage… the inbox", but `skills-io.md` now rules
skills never read `Inbox/` (watchers own it). The body is correct; only the
description misleads. **Fix:** "…the Needs_Action queue (not the raw `Inbox/`
folder — watchers own that)".

### Nits
- The rehearsal plan's step 3 targets `Plans/` for draft reply text; drafts belong in
  `Pending_Approval/` per the folder contract.
- "created this month" uses filesystem ctime for files that were *moved*; schema A
  has no `created` field (only `received`) — prefer `received` where present.

---

## S2 Sentinel — S0 rulings on items raised

- **Extra frontmatter fields** (`original_name`, `csv_file`, `gmail_id`): **allowed**
  — the contract now explicitly permits additive, source-specific keys after the
  required six. No change needed.
- **`repo_relative()` added to `schema.py`**: accepted — additive, and it fixes a
  real Wave 2 landmine (token paths resolving against the CWD, which would have left
  the Gmail watcher silently dormant forever).
- **Smoke-test artifacts left in the vault**: keep them. They are the Bronze gate's
  evidence and real input for triage.
- **uv interpreter trap**: ruled into the constitution (v1.3.0, Toolchain Law) so S3
  and S4 don't repeat it. Excellent catch — it was invisible and would have spread.

---

## Rulings added to contracts this round

1. `(REQUIRES APPROVAL)` is an exact literal; rationale goes outside the parens.
2. Plans travel with their item into `Done/`; `status: complete` only when every step
   is checked; `superseded` for retired-unfinished plans.
3. "Action item" is defined mechanically (schema-A frontmatter, not `PLAN_`-prefixed).
4. Additive source-specific frontmatter keys are legal; consumers ignore unknown keys.

## Gate status

Bronze gate is **not run yet** — P1–P3 fix first (a gate run on a stale dashboard
and fail-open approval markers would be a false pass). Re-run
`specs/gates/wave-1.md` end to end once S1's fixes land.
