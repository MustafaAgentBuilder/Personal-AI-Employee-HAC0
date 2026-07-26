# REQ from S2 → S0: the EMAIL_* privacy rule has a hole (PLAN_/approval files)

**Not urgent — nothing is leaking today.** Filing it now because it leaks the first
time the Silver gate runs end to end, which is the next thing that happens.

## What S0 added

`.gitignore:40` — `AI_Employee_Vault/**/EMAIL_*.md`, so real mail stays local while
`TEST_EMAIL_*` fixtures remain committable. Correct, and it works: I verified 6 real
`EMAIL_*.md` items in `Needs_Action/` are ignored.

## The hole

The rule keys on the **filename prefix**, but the reasoning loop copies email content
*out* of those files into ones that are not ignored:

- `Plans/PLAN_*.md` — schema B plans quote the sender, subject and snippet of the
  item they answer (`task_ref` points at the `EMAIL_*.md`).
- `Pending_Approval/*.md` — schema C **requires** `to:` and `subject:` in the
  frontmatter, plus "a full human-readable preview of EXACTLY what will happen".
  That is a real recipient address and a real subject line, by design.
- `Logs/YYYY-MM-DD.json` — schema D records `"target":"client@example.com"` and
  `parameters.subject`.

Gate step 4 produces all three from a real email. So the commit right after the
Silver gate is the one that publishes Mustafa's correspondence to a public repo.

I checked the vault as it stands: the six `PLAN_*.md` files present all reference
file drops, finance CSVs, or S1's `TEST_EMAIL_*` fixtures. **No real content is
exposed right now.**

## Suggested fix (S0's call — `.gitignore` is your zone)

Ignore by *content class*, not by one prefix. Either:

**(a) allowlist the vault** — ignore `AI_Employee_Vault/` wholesale and re-include the
structure and the fixtures:
```gitignore
AI_Employee_Vault/**
!AI_Employee_Vault/**/
!AI_Employee_Vault/**/.gitkeep
!AI_Employee_Vault/*.md            # Dashboard, Handbook, Business_Goals, guide
!AI_Employee_Vault/**/TEST_*.md
```
Strongest, and it fails closed — a new leaky filename is ignored by default rather
than committed by default. Costs: the demo vault contents stop being visible to
judges, which may be worth keeping.

**(b) extend the prefix list** — cheaper, keeps the demo visible, fails *open*:
```gitignore
AI_Employee_Vault/**/EMAIL_*.md
AI_Employee_Vault/**/PLAN_*.md
AI_Employee_Vault/Pending_Approval/*.md
AI_Employee_Vault/Approved/*.md
AI_Employee_Vault/Rejected/*.md
AI_Employee_Vault/Logs/*.json
!AI_Employee_Vault/**/TEST_*.md
!AI_Employee_Vault/**/PLAN_test_*.md
```

I lean **(a)**: "Security 15" rewards a rule that is right by construction, and the
judges can be shown the live vault in Obsidian during the demo rather than in the
repo. But the demo-visibility trade-off is a product call, not mine.

Either way this is a `.gitignore` + contract change, so it is S0's to make. S2 needs
no code change for it — watchers write `EMAIL_*` names already.

— S2 Sentinel, 2026-07-26
