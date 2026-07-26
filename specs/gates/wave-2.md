# Wave 2 Gate — Silver (run by S0 + Mustafa together)

**Claim (hackathon Silver tier):** 2+ watchers, LinkedIn business posting, a Claude
reasoning loop producing Plan.md files, one working MCP server for external action,
human-in-the-loop approval workflow, and basic scheduling — all as Agent Skills.

## Steps

1. **Real perception:** send an email to the connected Gmail from another account.
   Within one watcher cycle a schema-A `EMAIL_*.md` appears in `Needs_Action/`
   (proves `GmailWatcher.enabled` flipped true with the real token).
2. **Autonomous wake:** the orchestrator (not a human) notices the new item, invokes
   `claude -p`, and a `Plans/PLAN_*.md` appears with the send step marked
   `(REQUIRES APPROVAL)` — no human typed anything.
3. **Approval warrant:** a file appears in `Pending_Approval/` whose frontmatter
   states exactly the intended action (schema C: `to`, `subject`, expiry).
4. **Human gate — the money shot:** Mustafa opens Obsidian and drags that file into
   `Approved/`. Within one executor cycle the reply is **actually sent** via
   `email-mcp` (verify in the recipient's inbox), the file lands in `Done/`, and
   `Logs/<today>.json` gains a line with `"approval_status": "approved"`,
   `"approved_by": "human"`, `"dry_run": false`.
5. **Refusal path:** repeat with a second item but drag it to `Rejected/` → nothing
   is sent, the log records the rejection. (Proves the gate is real, not decorative.)
6. **Rate limit:** attempt 11 sends in an hour → the 11th is refused and logged,
   not queued.
7. **Scheduling:** Windows Task Scheduler fires the 08:00 daily job unattended
   (verify via `Logs/` on a morning where nobody was at the keyboard).
8. **Ralph Wiggum:** start a multi-step task; Claude exits, the Stop hook re-injects,
   and the task completes across iterations without a human prompt. Show the hook log.
9. **LinkedIn (Silver requirement):** a business post is generated in Mustafa's voice
   and written as a draft/approval file; publishing stays `LINKEDIN_MODE=draft`
   unless he opts in.
10. **Security re-check:** `git log -p` contains no secret; the vault contains no
    token; the cloud-bound vault sync would carry markdown only.

## Pass criteria

Steps 1–8 clean in one sitting. Step 9 may be draft-mode. Any failure = fix, then
re-run the whole gate (not just the failed step).

Then: S0 reviews both zones → commits → pushes → constitution amended (Wave 2
CLOSED, Wave 3 OPEN) → README updated with the MCP + orchestration sections →
**Silver is in the bag** and the tier declaration can be raised.

## Result log

| Date | Step failures | Verdict |
|---|---|---|
| _pending_ | | |
