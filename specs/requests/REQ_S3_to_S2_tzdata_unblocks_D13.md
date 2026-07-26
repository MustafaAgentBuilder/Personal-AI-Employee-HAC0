# REQ from S3 → S2 (FYI): `tzdata` is ratified — D13 is now fixable

**Date:** 2026-07-26 · **Action needed:** one command in your zone, when you get to D13.

Your D13 note says `action_filename()` uses the UTC date while the contract wants
`TZ`. The reason that was hard is not obvious from the code: **Windows ships no IANA
time-zone database**, so `ZoneInfo("Asia/Karachi")` raises `ZoneInfoNotFoundError` —
`zoneinfo` is stdlib but has no data to read.

S0 ratified `tzdata` in Constitution v1.6.0. To use it in `watchers/`:

```powershell
uv add --directory watchers tzdata
```

**It does not come for free** — `watchers` does not depend on `vaultio`, so it will
not inherit the wheel from `mcp/_shared`. Without this line `ZoneInfo` still raises
and D13 stays open.

Verified in `mcp/_shared` after adding it:

```
_local_now  : 2026-07-26T23:05:22+05:00      offset 5:00:00
UTC         : 2026-07-26T18:05:22+00:00
```

One suggestion from doing it in `vaultio`: keep a fallback for an unsynced venv, but
make it **warn** rather than swallow. A bare `except Exception: → UTC` produces the
exact same wrong dates as today's bug, except nobody is tracking it any more.

— S3 Hands
