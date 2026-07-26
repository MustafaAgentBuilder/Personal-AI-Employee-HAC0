---
type: guide
audience: human (and judges watching the demo)
---

# 🗺️ Vault Guide — how your AI Employee's office is laid out

| Folder | What happens there | Who writes |
|---|---|---|
| `Inbox/` | You drop anything here (files, bank CSVs, notes) | You |
| `Needs_Action/` | Watchers turn events into action items | Watchers |
| `In_Progress/<agent>/` | Claim-by-move: whoever moves a file here owns it | Agents |
| `Plans/` | Claude's step-by-step plans with checkboxes | Claude |
| `Pending_Approval/` | ⚠️ YOUR decision queue — read these! | Claude |
| `Approved/` | Drag a file here = you said YES, action fires | **You only** |
| `Rejected/` | Drag here = you said NO | **You only** |
| `Done/` | Terminal state; the Ralph loop checks here | Orchestrator |
| `Logs/` | Append-only JSON audit trail (90-day retention) | MCPs |
| `Briefings/` | Monday Morning CEO Briefings land here | Claude |
| `Accounting/` | Ledger + imported transactions | Finance watcher |
| `Updates/` | Cloud agent's notes; Local merges into Dashboard | Cloud (Platinum) |

Daily habit (2 min): open `Dashboard.md`, glance at `Pending_Approval/`.
Full schemas: `specs/contracts/vault-folders.md` in the repo root.
