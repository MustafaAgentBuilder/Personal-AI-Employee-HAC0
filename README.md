# Personal AI Employee — Hackathon 0 (PIAIC)

> Your life and business on autopilot. Local-first, agent-driven, human-in-the-loop.

An autonomous **Digital FTE** built with Claude Code + Obsidian: Python watchers
perceive (Gmail, files, finances), Claude reasons over a local vault via Agent
Skills, thin MCP servers act — and anything sensitive waits for a human to move an
approval file. Full design: `docs/superpowers/specs/2026-07-26-ai-employee-design.md`.
Build governance: `CLAUDE.md` (the Factory Constitution).

**Status:** Wave 0 — design ratified, factory constitution v1.0.0, repo initialized.

**Tier declaration:** _pending — staged build toward Platinum; declared at submission._

## Architecture (summary)

Watchers → `AI_Employee_Vault/Needs_Action/` → Orchestrator wakes `claude -p`
(Ralph Wiggum Stop hook) → Agent Skills plan → `Pending_Approval/` → human moves to
`Approved/` in Obsidian → approval-executor fires MCP (email / Facebook / Odoo) →
audit log + `Done/`.

## Security disclosure (summary — full version to ship with submission)

Secrets live only in `.env` + `secrets/` (gitignored from the first commit; see
`.env.example`). `DRY_RUN=true` is the global default. Payments are dry-run only, by
design, forever. HITL approval files gate all sensitive actions. Rate limits and an
append-only JSON audit log are enforced in the MCP layer. At Platinum, the cloud VM
receives a read-only Gmail token; the send-capable token never leaves the local PC.

## Setup

_Coming with Wave 1 (Bronze). Credential preparation guide:
`docs/credentials-setup.md`._
