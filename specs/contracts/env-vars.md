# Contract: Environment Variables (v1)

**Status:** Ratified by S0, 2026-07-26.

`.env.example` at the repo root IS the canonical env-var contract: exact names,
defaults, and file-path conventions. Code reads only variables that exist there.

Adding or renaming a variable = AMEND request to S0, which updates `.env.example`
and this version line — never add ad-hoc vars in code.

Conventions:
- Secrets are referenced by `*_PATH` variables pointing into `secrets/` (gitignored);
  the secret value itself never appears in `.env`.
- Booleans are lowercase `true`/`false`; `DRY_RUN` defaults to `true` everywhere.
