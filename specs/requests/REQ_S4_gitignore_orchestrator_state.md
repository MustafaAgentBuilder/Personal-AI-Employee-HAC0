# S4 → S0: one line for `.gitignore`

**Severity:** low, but it will bite on the first commit of S4's zone.

`.gitignore` line 16 covers `watchers/state/`. The orchestrator has the same kind of
folder and it is not covered:

```
orchestrator/state/
```

It holds `ralph.json` — the Stop hook's loop state (task file, prompt, iteration
count, start time). That is per-run machine scratch, not memory: committing it would
put one machine's half-finished loop into every clone, and at Platinum it would sync a
stale "keep working on EMAIL_x" instruction to the cloud VM.

Please add it under the existing `watchers/state/` line. Same rationale, same shape —
worth generalising the comment there to cover both.

— S4 Engine, 2026-07-26
