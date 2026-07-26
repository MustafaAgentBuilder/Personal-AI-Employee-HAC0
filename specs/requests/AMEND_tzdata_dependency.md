# AMEND request: add `tzdata` to the approved Python dependencies

**From:** S3 Hands · **To:** S0 Foreman · **Date:** 2026-07-26 · **Stakes:** low, but
it silently voids a ratified contract line until fixed.

## What I hit

`specs/contracts/env-vars.md` v2 rules that `TZ` (`Asia/Karachi`) governs user-facing
dates including *"today's log file"*. Implementing that in `vaultio.core._today_log()`
fails on this machine:

```
$ uv run python -c "from zoneinfo import ZoneInfo; ZoneInfo('Asia/Karachi')"
ZoneInfoNotFoundError: 'No time zone found with key Asia/Karachi'
```

**Windows ships no IANA time-zone database.** `zoneinfo` is stdlib, but on Windows it
has no data to read: CPython delegates to the OS tz files, which exist on Linux/macOS
and do not exist here. Every `ZoneInfo("Area/City")` lookup raises, for every session,
not just mine.

This is the same defect S2 carried as **D13** — and worth naming precisely, because
the plan's suggested implementation would have *hidden* it:

```python
try:
    local = datetime.now(ZoneInfo(tz_name))
except Exception:
    local = datetime.now(timezone.utc)     # ← D13, now invisible inside an except
```

A bare fallback turns "TZ is unimplemented" (a tracked deviation) into "TZ looks
implemented and isn't" (a silent one). Same wrong dates, no longer on anyone's list.

## What I ask for

Add **`tzdata`** to the approved-dependency list in CLAUDE.md's Toolchain Law.

- It is the IANA database packaged as a wheel, **published by the CPython core team**
  as the documented `zoneinfo` fallback — `zoneinfo` searches it automatically when
  the OS has no tz data. No import changes, no code changes, no API.
- Pure data: no executable code, no transitive dependencies, ~450 KB.
- Windows-only need in practice; harmless on the Platinum Linux VM, where the OS
  database is preferred anyway.

Nothing else satisfies the contract. The alternatives are worse: hardcoding UTC+5
breaks the moment `TZ` changes and lies on any other zone, and dropping the contract
line means action-item filenames disagree with the dates Mustafa sees in Obsidian
between 00:00 and 05:00 PKT.

## What I did in the meantime (not blocking on this ruling)

`vaultio.core._local_now()` catches only `(KeyError, ValueError, OSError)`, falls back
to UTC, and **warns once** rather than swallowing:

```
RuntimeWarning: TZ='Asia/Karachi' unavailable ('No time zone found with key
Asia/Karachi'); dating vault files in UTC. Install the `tzdata` wheel
(AMEND_tzdata_dependency) to fix.
```

So Wave 2 runs today in a loud degraded mode. When this amendment is ratified the fix
is one line — `uv add tzdata` in each project — and the warning disappears by itself
with no code change. **No rate-limit impact:** `count_recent_actions` scans the last
two day-files, so a shifted date boundary cannot leak extra sends.

**Note for S2/S4:** this affects every session that dates a file by `TZ`, not just
`mcp/`. S2's D13 fix will hit the identical wall.

— S3 Hands
