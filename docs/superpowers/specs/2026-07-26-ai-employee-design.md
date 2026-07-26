# Personal AI Employee — Design Spec

- **Date:** 2026-07-26
- **Status:** Approved in brainstorming session (S0); pending final user file review
- **Project:** Personal AI Employee Hackathon 0 (PIAIC / Panaversity) — "Building Autonomous FTEs"
- **Owner:** Mustafa (personal submission)
- **Source spec:** Hackathon guide Google Doc (downloaded 2026-07-26, 49.5 KB, read in full)

## 1. Summary & Mission

Build a **Digital FTE**: an autonomous AI employee that runs 24/7, perceives events
(Gmail, files, finances, later WhatsApp/socials), reasons with Claude Code over an
Obsidian vault, and acts through thin, auditable MCP servers — with file-based
human-in-the-loop approval for anything sensitive.

Golden Rule alignment: this is not "random AI." It is a working employee for
Mustafa's real personal/business affairs (email triage, invoicing, social presence,
accounting), judged on exactly the axes that matter commercially: Functionality 30%,
Innovation 25%, Practicality 20%, Security 15%, Documentation 10%.

## 2. Decisions Log (from brainstorming, 2026-07-26)

| # | Decision | Choice |
|---|---|---|
| D1 | Target tier | **Platinum, staged** — architect for Platinum from day one; build Bronze → Silver → Gold → Platinum; declare highest tier that is rock-solid |
| D2 | Real credentials | **Gmail/Google Workspace + Facebook Page** (user will follow our step-by-step guide, then hand over creds). WhatsApp / LinkedIn / X: built but dry-run/draft mode unless connected later. Banking: CSV-mock forever. Odoo: local Docker, no external account |
| D3 | Timeline | **No fixed date** — quality-gated: a wave ships only when its live gate passes |
| D4 | Business identity | **Personal** — Mustafa's personal PIAIC submission; personal Gmail + FB page; demo-grade (fictional) customers/amounts in Odoo; nothing sensitive in git |
| D5 | Build approach | **Mono-repo Factory** — one repo, vault as subfolder, parallel Claude sessions in the same directory under constitution-enforced disjoint ownership zones |
| D6 | Toolchain | Python 3.13 + UV everywhere (watchers, MCPs via official `mcp` SDK, orchestrator); Docker for Odoo; `claude -p` headless for runtime reasoning; Windows Task Scheduler locally, systemd on cloud VM |
| D7 | Git policy | Foreman-only (S0). Parallel sessions never run git |

## 3. Repo Layout

```
P:\Hackathon-00\                  ← git repo root = submission repo
├── CLAUDE.md                     ← THE CONSTITUTION (versioned; every session reads it first)
├── README.md                     ← submission README (setup, architecture, security disclosure)
├── .gitignore                    ← .env, secrets/, sessions, caches — from commit #1
├── .env.example                  ← documents every env var; real .env never committed
├── secrets/                      ← gitignored: OAuth tokens, FB page token, (later) WA session
├── AI_Employee_Vault/            ← Obsidian vault (user opens THIS folder in Obsidian)
│   ├── Dashboard.md              ← single-writer: local reasoning loop only
│   ├── Company_Handbook.md       ← rules of engagement, approval thresholds (user-owned values)
│   ├── Business_Goals.md
│   └── Inbox/ Needs_Action/ Plans/ In_Progress/ Pending_Approval/
│       Approved/ Rejected/ Done/ Logs/ Briefings/ Accounting/ Updates/
├── watchers/                     ← UV project: base_watcher, gmail, filesystem, finance_csv, [whatsapp]
├── mcp/                          ← thin MCP servers: email/ facebook/ odoo/ [linkedin_draft/]
├── orchestrator/                 ← orchestrator.py, watchdog.py, approval_executor.py, schedules/
├── .claude/                      ← skills/ agents/ hooks/ settings.json
├── specs/                        ← contracts/ sessions/ requests/ status/ gates/
├── docs/                         ← credentials-setup.md, architecture.md, superpowers/specs/
├── scripts/                      ← setup.ps1, task-scheduler XMLs, run/stop helpers
└── cloud/                        ← Platinum: VM deploy, systemd units, odoo/ (docker-compose), vault sync
```

Note: the stale, empty `.obsidian/` at repo root (leftover from an unused vault) is
removed; the real vault lives at `AI_Employee_Vault/` per the hackathon's naming.

## 4. Runtime Architecture & Dataflow

The hackathon's four layers, made concrete:

1. **Perception — Watchers** (`watchers/`): Python daemons poll Gmail
   (`google-api-python-client`, `is:unread is:important`), watch drop folders
   (`watchdog`), and parse bank CSVs → each event becomes a frontmattered `.md` in
   `AI_Employee_Vault/Needs_Action/`.
2. **Orchestration** (`orchestrator/`): master process watches vault folders and the
   clock. New `Needs_Action` item or a scheduled trigger → invoke Claude Code
   **headless** (`claude -p`) pointed at the vault, with the **Ralph Wiggum Stop
   hook** so Claude keeps iterating until the task file reaches `Done/` or max
   iterations. A `watchdog.py` supervisor restarts crashed watchers and alerts.
3. **Reasoning — Claude Code + Agent Skills** (`.claude/skills/`): triage, plan
   (`Plans/PLAN_*.md` with checkboxes), draft. Sensitive intents produce
   `Pending_Approval/*.md` files (schema below) instead of actions.
4. **HITL**: the user reviews approval files in Obsidian and drags them to
   `Approved/` (or `Rejected/`). The orchestrator's `approval_executor.py` watches
   `Approved/` and fires the matching MCP action.
5. **Action — MCP servers** (`mcp/`): thin, self-written, auditable servers (official
   `mcp` Python SDK): `email-mcp` (Gmail send), `facebook-mcp` (Graph API page
   posts), `odoo-mcp` (JSON-RPC), `linkedin-draft` (Playwright, draft-mode). Every
   server honors `DRY_RUN` and appends to the audit log.
6. Dashboard updated (single writer), files moved to `Done/`, JSON audit entry in
   `Logs/YYYY-MM-DD.json`.

## 5. The Session Factory (build-time multi-agent plan)

Parallel Claude Code tabs share this one directory. Conflict-freedom comes from law,
not copies — the same claim-by-move / single-writer pattern the Platinum runtime
uses.

### Org chart & ownership zones

| Session | Role | Writes ONLY in | Builds |
|---|---|---|---|
| **S0 Foreman** | Integrator (the original session) | `CLAUDE.md`, `specs/`, `docs/`, `README.md`, `.gitignore`, `.env.example`, all git ops | Constitution, contracts, credentials guide, reviews, merges, demo script |
| **S1 Librarian** | Vault & Skills | `AI_Employee_Vault/`, `.claude/skills/`, `.claude/agents/` | Vault structure + templates, all 10 Agent Skills, 3 runtime sub-agents |
| **S2 Sentinel** | Watchers | `watchers/` | base/gmail/filesystem/finance watchers (+ whatsapp later, deferred) |
| **S3 Hands** | MCP servers | `mcp/` | email-mcp, facebook-mcp, odoo-mcp, linkedin-draft; all DRY_RUN-capable |
| **S4 Engine** | Orchestration | `orchestrator/`, `.claude/hooks/`, `.claude/settings.json`, `scripts/` | orchestrator, watchdog, approval-executor, schedules, Ralph Wiggum Stop hook |
| **S5 Controller** | Business systems (Gold) | `cloud/odoo/` | Odoo 19 Community docker-compose + seed data; authors the briefing/audit contracts — the ceo-briefing skill itself is built by S1 and scheduled by S4 |
| **S6 Skypilot** | Cloud (Platinum) | `cloud/` (except odoo/ during Wave 3) | VM deploy, systemd, git vault sync, cloud/local work-zone split |

Build-phase ownership governs *sessions*; at runtime the vault is written by the
running system per the vault contract, not by build sessions.

### The Seven Laws (constitution core — full text lives in CLAUDE.md)

1. **Zone law**: write only inside your zone. Cross-zone needs → file a request in
   `specs/requests/REQ_<from>_<topic>.md` and stop.
2. **Contract law**: interfaces are files. Frontmatter schemas, folder semantics,
   env-var names, MCP tool names live in `specs/contracts/`. Code obeys contracts.
3. **Git law**: only S0 runs git. Zone-by-zone commits after review.
4. **Secrets law**: secrets live in `.env`/`secrets/` only — never in git, never in
   the vault (the vault syncs to cloud at Platinum).
5. **Status law**: each session appends progress to `specs/status/<session>.md`
   (its own file — no shared writes).
6. **Amendment law**: any session may propose `specs/requests/AMEND_*.md`; S0 merges
   into CLAUDE.md with a version bump + changelog line.
7. **Done law**: a zone is done when its tests pass, its dry-run demo runs, and its
   README section exists. Claims of "done" require shown output (verification law).

### Waves & live gates

| Wave | Tier | Active sessions | Live gate (must pass, scripted in specs/gates/) |
|---|---|---|---|
| 1 | Bronze | S1 + S2 (2 tabs) | Drop file in `Inbox/` → triage → `Plans/` → `Done/`, zero credentials |
| 2 | Silver | S3 + S4 (+S2 finish) | Real Gmail arrives → plan → user approves in Obsidian → real send via email-mcp; 8am daily briefing fires from Task Scheduler; LinkedIn draft generated |
| 3 | Gold | S5 + S3 (socials) | Invoice in Odoo via MCP; live FB Page post; Sunday audit → Monday CEO Briefing with real Odoo numbers; Ralph loop completes a multi-step task unattended |
| 4 | Platinum | S6 | Official demo: email arrives while local PC off → cloud drafts + writes approval file → user returns, approves → local sends → `Done/` |

Max 3 concurrent tabs (plus S0) — beyond that the human approver becomes the
bottleneck and sessions starve on unfinished contracts.

## 6. Contracts (specs/contracts/)

- `vault-folders.md` — folder semantics, lifecycle (Needs_Action → In_Progress →
  Pending_Approval → Approved → Done), claim-by-move rule, single-writer rules,
  frontmatter schemas for: action item, plan, approval request, audit log entry.
  **Written at Wave 0 (this session) — it is the master interface.**
- `env-vars.md` — canonical env var names (matches `.env.example`).
- `mcp-tools.md` — tool names/signatures each MCP exposes (S3 authors, S0 ratifies).
- `skills-io.md` — each Agent Skill's trigger, inputs, outputs (S1 authors, S0 ratifies).

## 7. Capability Inventory (build vs. buy)

| Capability | Verdict | How |
|---|---|---|
| Gmail reading | Buy lib, build thin | `google-api-python-client` + ~80-line watcher |
| Gmail sending | Build thin MCP | official `mcp` SDK + Gmail API; auditable ~100 lines |
| File watching | Build trivial | polling scanner with JSON seen-store (30s cadence; fewer deps and easier to unit-test than the `watchdog` lib) |
| Bank/finance | Build trivial | CSV-drop parser → `Accounting/Current_Month.md` |
| WhatsApp | Defer | Playwright web session; dry-run only unless user opts in |
| LinkedIn posting | Build, draft-mode default | Playwright poster; real only if user connects |
| Facebook Page (+IG) | Build thin MCP | Meta Graph API `pages_manage_posts`; dev-mode works for own page |
| X/Twitter | Stub | Dry-run drafts; optional free-tier later |
| Odoo accounting | Buy image, build thin MCP | `odoo:19` Docker Compose + JSON-RPC MCP |
| Ralph Wiggum loop | Adapt official | Anthropic ralph-wiggum reference → our Stop hook |
| Orchestrator/watchdog | Build (core IP) | Python |
| Scheduling | Buy OS | Task Scheduler (local), systemd (cloud) |
| Reasoning | Buy | `claude -p` headless + `.claude/settings.json` allowlists |

## 8. Agent Skills Roster (S1; hackathon mandates AI functionality as skills)

`triage-inbox`, `plan-task`, `draft-email-reply`, `generate-invoice`,
`request-approval`, `ceo-briefing`, `social-post-draft`, `accounting-entry`,
`update-dashboard`, `audit-log` — each a `SKILL.md` with schema-locked I/O per
`specs/contracts/skills-io.md`.

## 9. Runtime Sub-agents (3, lean by design)

- `email-triager` — fast model, high-volume classification
- `briefing-analyst` — deep weekly audit reasoning
- `social-copywriter` — posts in Mustafa's voice, reads Handbook

Build-time "sub-agents" are the S1–S6 sessions themselves plus S0's adversarial
review workflows at wave gates (finders → verifiers) before any zone commit.

## 10. Security

- `.gitignore` blocks `.env` + `secrets/` from **commit #1**; `.env.example`
  documents every var; README carries the security disclosure (judging requires it).
- **DRY_RUN=true is the global default**; flipping to real is per-connector and
  deliberate. Payments remain dry-run forever (no real banking API — non-goal).
- **HITL hard rules** (not Claude-configurable): all payments, messages to new
  contacts, bulk sends, and (initially) every social post require an approval file
  moved by the human. Auto-approve thresholds live in `Company_Handbook.md`, edited
  only by the user.
- **Rate limits** in MCPs: ≤10 emails/hour, ≤3 posts/day. **Audit log**: every MCP
  call appends the doc's JSON schema (`approved_by`, `result`, …) to `Logs/`,
  retained ≥90 days.
- **Platinum scope split**: cloud VM gets a *read-only* Gmail token (triage/draft);
  the send-capable token exists only on the local PC. "Cloud drafts, local executes"
  enforced by OAuth scopes, not by promises. Cloud never receives WhatsApp sessions,
  banking data, or payment tokens.

## 11. Testing

- Unit tests with fixtures (fake Gmail payloads, sample CSVs) — no live creds in tests.
- Dry-run integration test per MCP server.
- One synthetic end-to-end golden path: drop file → triage → plan → approve →
  dry-run action → Done.
- Each wave ends with its **live gate** (Section 5) scripted step-by-step in
  `specs/gates/wave-N.md`; the gate is the definition of shipped.
- TDD (superpowers) for watcher/MCP logic where it has real branching.

## 12. Submission Pack (S0)

README (setup + architecture diagram + security disclosure), 5–10 min demo video
script mapped to judging weights, tier declaration, submission form checklist
(https://forms.gle/JR9T1SJq5rmQyGkGA), and `docs/credentials-setup.md` — the
step-by-step guide Mustafa follows to produce Gmail OAuth + FB Page credentials
(delivered first; Google consent-screen setup has lead time).

## 13. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| Google OAuth consent verification delay | Run app in *testing* mode with Mustafa as test user — no verification needed |
| Meta page token expiry (~60 days) | Document long-lived Page token flow + refresh steps in credentials guide |
| WhatsApp ToS fragility | Deferred; dry-run only; never a gate dependency |
| Windows sleep kills watchers | Task Scheduler wake settings; Platinum cloud tier is the real fix |
| Docker Desktop/WSL2 missing for Odoo | Prereq check in credentials guide before Wave 3 |
| Headless `claude -p` permission prompts | Project `.claude/settings.json` allowlists (S4), reviewed by S0 |
| Parallel-session file collisions | Zone law + Foreman-only git; violations caught at review |

## 14. Non-goals

Real banking APIs or real payment execution; multi-user support; web frontend
(Obsidian is the GUI); Vercel/Next.js stack; X/WhatsApp as gate dependencies;
anything that doesn't move a judging criterion or the Golden Rule.
