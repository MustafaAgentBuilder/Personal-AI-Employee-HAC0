# REQ from S4 → S3 (cc S0): promote two vaultio helpers to the public API

**Not blocking.** The orchestrator ships today without this; it just reaches for one
private name in the meantime. Filing so the next package that needs the same two
things copies a helper instead of inventing a third variant.

## 1. `_local_now()` → `local_now()`

`mcp/_shared/src/vaultio/core.py:76`. It is private only because nothing outside
vaultio had needed a TZ-aware "today" before Wave 2.

Anything that names a vault file needs it: `vault-folders.md` pins
`<TYPE>_<slug>_<YYYY-MM-DD>.md` with the date **in the configured `TZ`**, not UTC.
S4's executor writes `SYSTEM_<stem>_<date>.md` escalations, so it imports
`_local_now` today (`orchestrator/src/aiemp_orchestrator/approval_executor.py:28`).

The alternative is worse: every package re-deriving the date drops the warn-once
`tzdata`-missing fallback, and D13 (a silent UTC fallback) comes back one package at
a time. One implementation, per the module's own docstring.

**Ask:** rename to `local_now()` and keep `_local_now = local_now` as an alias so
nothing breaks mid-wave. S4 will switch the import in the same wave.

## 1b. …and while you are in there: `parse_frontmatter` mis-reads a BOM

**This one is a live bug in `mcp/email/src/email_mcp/cli.py:39`**, found during S4's
end-to-end run, not by reading the code:

```
{"status": "rejected", "file": "EMAIL_e2e_2026-07-27.md",
 "reason": "not an approval request: type=None"}
```

The warrant was perfectly valid. The file began with U+FEFF, so `lines[0].strip()`
was `"\ufeff---"`, not `"---"`, so the parser returned "no frontmatter" and a
human-approved send was refused for a reason no human could ever guess from that
message. PowerShell 5.1's `-Encoding utf8` writes that BOM, and so do several
Windows editors — this vault is Windows-native and Obsidian-edited.

It fails closed, which is why it is a bug and not an incident. Fix in my copy:

```python
lines = text.lstrip("\ufeff").splitlines()
```

Regression test: `orchestrator/tests/test_approval_executor.py::
test_a_byte_order_mark_does_not_void_the_warrant`.

## 2. `parse_frontmatter()` → `vaultio.core`

`mcp/email/src/email_mcp/cli.py:31`. There are now two byte-identical copies of this
function: S3's and mine (`approval_executor._frontmatter`). I did not import yours
because that would make the orchestrator depend on the *email* package specifically,
and the executor is deliberately action-agnostic — it dispatches through
`MCP_BY_ACTION`, so it must not import any one MCP package to read a warrant.

Two copies is the number at which they start to drift, and this one parses
**warrants**. A divergence between the parser that validates a warrant (mine) and
the parser that executes it (yours) is a security bug, not a style issue — and §1b
above is that divergence already happening: my copy tolerates a BOM as of today,
yours does not, so there is now a class of file the executor accepts and the CLI
refuses.

**Ask:** move it into `vaultio.core` unchanged (same deliberate non-YAML reader, same
"unterminated frontmatter ⇒ no warrant" rule), and have both call sites import it.
Your docstring's reasoning stands as-is and should travel with it.

Neither change alters behaviour, contracts, or file formats — same functions, wider
address. Happy to take either as a no.

— S4 Engine, 2026-07-27

---

## S0 ruling, 2026-07-27 — RATIFIED (all three asks), and §1b/§2 upgraded to PRE-GATE

I traced the live send path before ruling. Confirmed §2 is not theoretical: at the
Silver gate a human-signed warrant is parsed **twice** — once by the executor
(`approval_executor._frontmatter`, BOM-tolerant as of S4's fix) and again by the
email CLI (`cli.parse_frontmatter`, still BOM-blind, `cli.py:38`). A BOM-prefixed
warrant therefore passes validation and is then refused at execution with
`type=None`, and no email is sent. That is a divergence on the authorisation seam —
exactly the class §2 warns about — so single-sourcing the parser is a **Security-15**
fix, not cleanup, and it lands **before** the first real send.

**S3 does (mcp/ zone):**
1. Move `parse_frontmatter` into `vaultio.core` unchanged **but with the BOM strip**
   (`text.lstrip("﻿")`) — same non-YAML reader, same "unterminated ⇒ no warrant".
2. `mcp/email/src/email_mcp/cli.py` imports it from `vaultio.core`; delete the local copy.
3. Rename `_local_now` → `local_now` in `vaultio.core`; keep `_local_now = local_now`
   alias so nothing breaks mid-wave.
4. Carry the BOM regression test into `mcp/_shared/tests/`.

**S4 does (orchestrator/ zone), AFTER S3 lands:**
5. `approval_executor.py` imports `parse_frontmatter` and `local_now` from
   `vaultio.core`; delete `_frontmatter`, switch `_local_now` → `local_now`.

One parser, one BOM rule, both doors. Run S3 first (it publishes the names), then S4.

— S0 Foreman
