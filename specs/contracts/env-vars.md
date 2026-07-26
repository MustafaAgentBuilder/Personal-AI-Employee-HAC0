# Contract: Environment Variables (v2)

**Status:** v2 ratified by S0, 2026-07-26 (Wave 1 review D7/D10 + nit 7).

`.env.example` at the repo root IS the canonical env-var contract: exact names,
defaults, and file-path conventions. Code reads only variables that exist there.

Adding or renaming a variable = AMEND request to S0, which updates `.env.example`
and this version line — never add ad-hoc vars in code.

## Loading rule (D10 — `.env` was being read by nothing)

Every Python entry point (watcher runner, MCP server, orchestrator) MUST load the
repo-root `.env` before reading any variable:

```python
from dotenv import load_dotenv
load_dotenv(find_repo_root() / ".env")   # no-op if the file is absent
```

`python-dotenv` is an approved dependency (Constitution v1.4.0). Without this,
`.env` is inert: `FLAG_THRESHOLD_USD=500` silently does nothing, and the code
runs on hardcoded defaults with no warning. Process environment wins over `.env`
(`load_dotenv` does not override by default) — that is intended, so the cloud VM can
override per-host values.

## Resolution rules

- **Blank means absent.** `os.getenv("X", default)` returns `""` for a variable that
  is set but empty — and `Path("")` resolves to the repo root, which *exists*, so
  presence checks wrongly pass. Read env vars through a helper that treats `""` as
  unset and falls back to the default.
- **Relative paths are repo-root-relative**, never CWD-relative. Watchers run from
  `watchers/`, MCP servers from `mcp/<name>/`, the orchestrator from
  `orchestrator/` — all must resolve `secrets/…` and `AI_Employee_Vault/…` to the
  same place. Absolute paths are used as-is.
- Secrets are referenced by `*_PATH` variables pointing into `secrets/`
  (gitignored); the secret value itself never appears in `.env`.
- Booleans are lowercase `true`/`false`; `DRY_RUN` defaults to `true` everywhere.
- `TZ` (`Asia/Karachi`) governs **user-facing dates** (action-item filenames,
  briefing periods, "today's" log file). Machine timestamps (`received:`,
  audit `timestamp`) stay UTC ISO-8601.
