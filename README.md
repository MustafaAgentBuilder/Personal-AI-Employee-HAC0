# Personal AI Employee — Hackathon 0 (PIAIC)

> Your life and business on autopilot. Local-first, agent-driven, human-in-the-loop.

An autonomous **Digital FTE** built with Claude Code + Obsidian. Python watchers
perceive the world (file drops, bank CSVs, Gmail), Claude reasons over a local
Obsidian vault through Agent Skills, and thin MCP servers act — but anything
sensitive stops and waits for a human to drag an approval file into `/Approved`.

**Status:** 🏅 **Bronze tier passed** (2026-07-26) — perception + reasoning verified end to end. Wave 2 (Silver) in progress.
**Tier declaration:** Bronze secured; staged build continuing toward Platinum — final tier declared at submission.

## Architecture

```
   Gmail / file drops / bank CSVs
              │
              ▼
   ┌─────────────────────┐   Python 3.14 + UV, polling watchers
   │  PERCEPTION         │   watchers/  →  writes schema-A markdown
   └─────────┬───────────┘
             ▼
   ┌───────────────────────────────────────────────────────┐
   │  OBSIDIAN VAULT  (AI_Employee_Vault/)                  │
   │  Inbox → Needs_Action → In_Progress → Plans →          │
   │  Pending_Approval → Approved/Rejected → Done + Logs    │
   └─────────┬─────────────────────────────────────────────┘
             ▼
   ┌─────────────────────┐   Claude Code + Agent Skills
   │  REASONING          │   .claude/skills/ → triage, plan, dashboard, audit
   └─────────┬───────────┘
             ▼
   ┌─────────────────────┐   ⚠️ human drags file to /Approved
   │  HUMAN-IN-THE-LOOP  │
   └─────────┬───────────┘
             ▼
   ┌─────────────────────┐   MCP servers (Wave 2+): email, Facebook, Instagram, Odoo
   │  ACTION             │   every call rate-limited, DRY_RUN-aware, audit-logged
   └─────────────────────┘
```

The vault is the API between layers: every folder means something, every file
carries frontmatter, and the contract is written down in
`specs/contracts/vault-folders.md`.

## Perception — the Watchers (`watchers/`)

Python 3.14 + UV. Each watcher implements `check_once() -> list[Path]`, so it is
unit-testable without daemons or network. `run_watchers.py --once` runs a single
pass; the Wave 2 orchestrator adopts the same loop.

| Watcher | Watches | Produces |
|---|---|---|
| `InboxWatcher` | `Inbox/` file drops (ignores `.md`/`.csv`) | `FILE_DROP_*.md` action item |
| `FinanceWatcher` | `Inbox/*.csv` bank exports | ledger rows in `Accounting/Current_Month.md` + one summary item; flags any transaction over the Handbook threshold |
| `GmailWatcher` | unread Gmail | `EMAIL_*.md` action item — **dormant until a token exists**, so the system runs credential-free |

A JSON `SeenStore` makes every watcher idempotent: re-running never double-reports.

## Reasoning — Agent Skills (`.claude/skills/`)

Four skills give the employee its Bronze loop. Claude Code auto-discovers them; each
`description:` carries the phrases that trigger it.

| Skill | Fires when | What it does |
|---|---|---|
| `triage-inbox` | "triage", "process inbox", "check needs action" | Reads every pending item in `Needs_Action/`, checks it against `Company_Handbook.md`, sets priority, routes it: trivial → `Done/`, actionable → claimed into `In_Progress/local/` and planned, sensitive → escalated to the human |
| `plan-task` | chained by `triage-inbox`, or on a filename | Turns one claimed item into `Plans/PLAN_<slug>.md` — 3–7 concrete steps, with every step that would send/post/pay/contact anyone marked `(REQUIRES APPROVAL)` |
| `update-dashboard` | after any vault change, or "refresh the dashboard" | Sole writer of `Dashboard.md`; rebuilds status, activity, and stats from live folder contents |
| `audit-log` | every move or state change | Appends one schema-D JSON line to `Logs/<date>.json`; append-only |

**The chain:** one "Triage the inbox" runs
`triage-inbox → plan-task → update-dashboard`, with `audit-log` lines throughout.

**What the skills cannot do.** They have no send, post, or pay tools — those don't
exist until the Wave 2 MCP servers land. External actions can only appear as
unchecked `(REQUIRES APPROVAL)` steps in a plan. They never delete files (`Done/` is
the only terminal move) and never edit `Company_Handbook.md` or `Business_Goals.md`
— the human owns those; the AI can only propose changes via `Pending_Approval/`.

## Human-in-the-loop

Sensitive actions become a markdown file in `Pending_Approval/` describing exactly
what will happen. Approve by dragging it to `Approved/` in Obsidian; reject by
dragging it to `Rejected/`. The Wave 2 approval-executor acts **only** on files in
`Approved/`, and the frontmatter of that file is the entire warrant for the action.

## Security disclosure

- **Secrets never touch git or the vault.** They live in `.env` and `secrets/`, both
  gitignored since the first commit (`.env.example` documents every variable). The
  vault is what syncs to the cloud at Platinum, so it must stay secret-free.
- **`DRY_RUN=true` is the global default.** Connectors go live one at a time,
  deliberately. **Payments are dry-run only, permanently** — no banking API is
  wired, by design.
- **HITL gates** every payment, message to a new contact, bulk send, and social post
  (thresholds are the human's to edit in `Company_Handbook.md`).
- **Rate limits** (≤10 emails/hour, ≤3 posts/day) live in the MCP layer, and every
  action appends a JSON audit line to `Logs/` retained ≥90 days.
- **Platinum scope split:** the cloud VM gets a read-only Gmail token; the
  send-capable token never leaves the local machine. Cloud drafts, local sends.

## Repo layout

```
AI_Employee_Vault/   the Obsidian vault (open THIS folder in Obsidian)
watchers/            perception layer (UV project, pytest)
.claude/skills/      Agent Skills — the reasoning layer
mcp/                 MCP servers (Wave 2+)
orchestrator/        scheduling, approval executor, Ralph Wiggum loop (Wave 2)
cloud/               Odoo + always-on deployment (Waves 3–4)
specs/               contracts, per-session plans, gates, requests, status
docs/                design spec, credentials setup guide
CLAUDE.md            the Factory Constitution governing all build sessions
```

## Setup

```powershell
git clone https://github.com/MustafaAgentBuilder/Personal-AI-Employee-HAC0
cd Personal-AI-Employee-HAC0
copy .env.example .env          # fill in later; Bronze needs no credentials
cd watchers && uv sync          # Python 3.14 (see CLAUDE.md toolchain note)
uv run pytest -v                # all tests green
uv run python run_watchers.py --once
```

Then open `AI_Employee_Vault/` in Obsidian and, in a Claude Code session at the repo
root, say **"Triage the inbox."** Credentials (Gmail, Facebook, Instagram) are only
needed from Wave 2 onward — the walkthrough is in `docs/credentials-setup.md`.

## How this was built

Seven Claude Code sessions with disjoint ownership zones, governed by `CLAUDE.md`
(the Constitution): one integrator plus specialists for the vault/skills, watchers,
MCP servers, orchestration, business systems, and cloud. Sessions never write
outside their zone — they file requests in `specs/requests/` instead — and only the
integrator runs git. The same claim-by-move discipline the runtime uses for agents
is what keeps the humans' build sessions from colliding.
