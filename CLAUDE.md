# AI Employee Factory — Constitution v1.5.0

Project: **Personal AI Employee Hackathon 0** (PIAIC) — building a Digital FTE.
Owner: Mustafa. Full design: `docs/superpowers/specs/2026-07-26-ai-employee-design.md`.

## Mission

Build an autonomous AI employee — Watchers (perception) → Obsidian vault (memory/GUI)
→ Claude Code + Agent Skills (reasoning) → MCP servers with human-in-the-loop
approvals (action) → Orchestrator (scheduling/health). Tiers Bronze → Silver → Gold →
Platinum, each shipped only when its live gate passes.

Golden Rule: real problem, trust, money, industry value. No feature that doesn't move
a judging criterion (Functionality 30, Innovation 25, Practicality 20, Security 15,
Docs 10) or daily usefulness.

## Identity Protocol — WHO ARE YOU?

Every Claude session in this repo has exactly one identity, given by the user's first
message ("You are Session S2 …"). If you were not told, ASK before touching anything.

| Session | Role | Your zone (write ONLY here) |
|---|---|---|
| S0 Foreman | Integrator, reviews, ALL git | `CLAUDE.md`, `specs/`, `docs/`, `README.md`, `.gitignore`, `.env.example` — with two open-write exceptions for everyone: any session may CREATE new files in `specs/requests/` and may append to its own `specs/status/<session>.md` |
| S1 Librarian | Vault & Skills | `AI_Employee_Vault/`, `.claude/skills/`, `.claude/agents/` |
| S2 Sentinel | Watchers | `watchers/` |
| S3 Hands | MCP servers | `mcp/` |
| S4 Engine | Orchestration | `orchestrator/`, `.claude/hooks/`, `.claude/settings.json`, `scripts/` |
| S5 Controller | Business/Odoo (Gold) | `cloud/odoo/` |
| S6 Skypilot | Cloud (Platinum) | `cloud/` (during Wave 3, `cloud/odoo/` belongs to S5; from Wave 4 S6 may edit it for VM deployment) |

## The Seven Laws

1. **Zone law** — Write only inside your zone. Need a change elsewhere? Write
   `specs/requests/REQ_<you>_<topic>.md` (what, why, exact proposed content) and
   continue with what you CAN do. Never edit another zone "just this once."
2. **Contract law** — Interfaces are files in `specs/contracts/` (folder semantics,
   frontmatter schemas, env-var names, MCP tool names, skill I/O). Code obeys
   contracts, never assumptions. Contract change = request to S0, not a local hack.
3. **Git law** — Only S0 runs git commands. Ever. Other sessions build files; S0
   reviews and commits zone-by-zone. (Parallel git in one working tree corrupts the
   shared index.)
4. **Secrets law** — Secrets exist only in `.env` and `secrets/` (both gitignored).
   NEVER in git, NEVER inside `AI_Employee_Vault/` (the vault syncs to a cloud VM at
   Platinum). Every action honors `DRY_RUN=true` default. Rate limits: ≤10
   emails/hour, ≤3 posts/day.
5. **Status law** — Append a dated entry to `specs/status/<your-session>.md` when you
   start, when you finish a component, and when you stop. That file is yours alone;
   never write another session's status file.
6. **Amendment law** — Constitution improvements are welcome: propose
   `specs/requests/AMEND_<topic>.md`. S0 merges accepted amendments here with a
   version bump and a changelog line. The constitution evolves every wave.
7. **Done law** — "Done" = tests pass + dry-run demo runs + your README section
   drafted + status file updated, with output shown. No claims without evidence.

## Toolchain Law

**Python 3.14 (this machine's installed version — never download another
interpreter; it satisfies the hackathon's "3.13 or higher")** + **UV** for
everything Python (watchers, MCP servers via official `mcp` SDK, orchestrator).
**Approved Python dependencies** (anything else needs an AMEND):
`google-api-python-client`, `google-auth-oauthlib`, `python-dotenv`, `tzdata`
(IANA tz database wheel — Windows ships none; ratified from
`AMEND_tzdata_dependency`), `mcp` (Wave 2), `playwright` (Wave 2+), dev: `pytest`,
`ruff`. Every entry point must
`load_dotenv(repo_root/".env")` — see `specs/contracts/env-vars.md`.
Docker Compose for Odoo 19 Community. `claude -p` headless for runtime reasoning.
Windows Task Scheduler (local) / systemd (cloud VM). Playwright Python for browser
automation. No Node services, no databases, no web frontends — Obsidian IS the GUI.
Don't introduce a technology the design doesn't name without an approved amendment.

> ⚠️ **uv trap (found by S2 in Wave 1 — applies to S3 and S4 too):** `uv init`
> silently prefers a uv-cached interpreter over your PATH Python; it picked 3.13.1
> with no error or warning. After `uv init`, ALWAYS verify `uv run python -V`
> prints **3.14.x**. If it doesn't: set `.python-version` to `3.14` and
> `requires-python = ">=3.14"` in `pyproject.toml`, then
> `rm -r .venv uv.lock; uv sync --python C:\Python314\python.exe`.
> `requires-python` is the important half — it turns a silent wrong pick into a
> hard resolution error.

## HITL Hard Rules (runtime, not negotiable by any session or skill)

Always require an approval file in `Pending_Approval/` (human moves it in Obsidian):
payments (all — and payments stay DRY_RUN forever in this project), messages to new
contacts, bulk sends, and every social post until the user loosens
`Company_Handbook.md`. The orchestrator executes only from `Approved/`.

## Current State — Wave 1 (Bronze) delivered (amend each wave)

- [x] **Wave 0**: design, constitution, contracts, plans, GitHub repo live:
      https://github.com/MustafaAgentBuilder/Personal-AI-Employee-HAC0
- [x] **Credentials — ALL DONE** (not needed until Wave 2): Gmail OAuth client
      (Internal), Meta app `AI-Employee00`, Page **AI.Mustafa**
      (`FB_PAGE_ID=1217992011400756`) with a **never-expiring** Page token,
      Instagram app. WhatsApp needs only a QR scan when its watcher ships.
- [x] **Wave 1 — S1 Librarian**: 4 Agent Skills live in `.claude/skills/`
      (triage-inbox, plan-task, update-dashboard, audit-log); contract ratified at
      `specs/contracts/skills-io.md`.
- [x] **Wave 1 — S2 Sentinel**: `watchers/` UV project — schema/base/inbox/finance/
      gmail watchers + `run_watchers.py`, tests green on Python 3.14.
- [x] **🏅 BRONZE GATE PASSED** 2026-07-26 (`specs/gates/wave-1.md` holds the
      evidence). Review found and fixed a fail-open HITL defect and three reproduced
      data-loss bugs first; the gate then ran clean on hostile inputs (same-stem file
      collision, a pipe inside a bank memo). 46 tests green.
- [ ] **Wave 2 (Silver) — OPEN**: S3 Hands (`mcp/email`, then socials) + S4 Engine
      (orchestrator, approval-executor, Ralph Wiggum Stop hook, Task Scheduler).
      Contracts ready: `specs/contracts/mcp-tools.md`, gate: `specs/gates/wave-2.md`.
      S0 writes the detailed S3/S4 plans before those tabs launch.
      Carry-over into Wave 2: `specs/requests/REQ_S2_wave2_carryover.md` (Gmail
      pagination D9, self-activation D11, settle-check D12, TZ filenames D13).

## Operating the Factory (guide for Mustafa)

1. Open a new Claude Code tab in `P:\Hackathon-00`.
2. First message: `You are Session S<n>. Read CLAUDE.md, then specs/sessions/S<n>.md,
   check specs/requests/ for items addressed to you, and execute your plan.`
3. Run at most 3 build tabs at once (plus S0). When a session says a gate or review
   is needed, come back to S0 (this tab) to integrate and commit.
4. To change the rules: tell any session; it files an AMEND request; S0 ratifies.

## Session Start Ritual (every session, every time)

1. Read this file fully. 2. Read `specs/sessions/<you>.md`. 3. Read the contracts
your plan lists. 4. Check `specs/requests/` for items naming you. 5. Append a
"starting" line to your status file. 6. Work strictly inside your zone. 7. Before
stopping: status update + (if needed) requests filed.

## Amendment Log

| Version | Date | Change |
|---|---|---|
| 1.6.0 | 2026-07-26 | Wave 2 builds landed (124 tests). **S4 found and closed a HITL self-approval hole** (`Approved/` is human-write-only, guard hook + contract rule). Exit-code taxonomy ratified (0/2/1). Rate limits count only non-dry-run successes. `tzdata` approved. Orchestrator env vars added. `.mcp.json` registered (email server; DRY_RUN true) |
| 1.5.0 | 2026-07-26 | **Bronze gate PASSED** — Wave 1 CLOSED, Wave 2 (Silver) OPEN. Both zones fixed and re-verified (46 tests, ruff clean); gate evidence in `specs/gates/wave-1.md` |
| 1.4.0 | 2026-07-26 | Wave 1 review rulings: `python-dotenv` approved (`.env` was inert — read by nothing); approved-dependency list made explicit; vault durability rules (atomic replace, at-most-once accounting, content-identity dedupe, markdown escaping); filename rule pinned to `<TYPE>` + uniqueness; `Accounting/` write ownership; TZ governs user-facing dates |
| 1.3.0 | 2026-07-26 | Wave 1 (Bronze) delivered by S1+S2 and reviewed. Toolchain law: uv-cached-interpreter trap + verification step (from `REQ_S2_uv_python_pin`). `specs/contracts/skills-io.md` ratified (from `REQ_S1_skills-io-contract`), including the Inbox→Needs_Action layer ruling |
| 1.2.0 | 2026-07-26 | Toolchain law: use the machine's installed Python 3.14, never download an interpreter (Mustafa's call). All credentials obtained (Gmail, FB Page "AI.Mustafa", IG) |
| 1.1.0 | 2026-07-26 | Vault skeleton bootstrapped by S0 (one-time scaffolding exception to Zone law; S1 owns `AI_Employee_Vault/` from Wave 1). Wave 0 state updated; GitHub remote recorded |
| 1.0.0 | 2026-07-26 | Founding constitution: identity protocol, Seven Laws, toolchain, HITL hard rules, Wave 0 state |
