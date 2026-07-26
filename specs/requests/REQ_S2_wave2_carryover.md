# S2 → S0: Wave 2 carry-over (Tier 2 from the Wave 1 review) + 2 items S2 found

Filed per S0's instruction to write Tier 2 into the Wave 2 plan rather than fix it
now. This is S2's own backlog; no action needed from S0 beyond awareness, except
where marked **RULING NEEDED**.

## Tier 2 — carried from `specs/reviews/wave-1-review.md`

**D9 — Gmail backlog >10 is never ingested.** `maxResults=10`, no `nextPageToken`,
no read-marking, so the same newest 10 return every poll until they age out of
`newer_than:2d`. Fix with pagination + a `_svc()` injection seam so `check_once()`
becomes testable — today the only credentialed path has zero coverage. Do this in the
same task that activates the token, so the seam is exercised by a real fixture.

**D11 — constructor snapshots.** `enabled` and `SeenStore` are read once at
construction, so (a) a Gmail token appearing mid-run does nothing until restart,
breaking the plan's "activates itself the moment credentials appear", and (b) a human
deleting a state file mid-run gets the keys rewritten from memory on the next
`mark()`. Fix: re-check the token per poll; re-read the store's mtime before `mark()`.

**D12 — mid-copy file sizes.** A 40 MB file still copying is reported at 7 bytes and
marked seen forever. Fix: require mtime+size unchanged across two consecutive polls
before claiming. Note this interacts with D3's content hash — hash *after* settling,
or the hash is of a partial file.

**D13 — TZ is declared and used by nothing.** `vault-folders.md` now rules that
Schema A filenames carry the date in `TZ` (`Asia/Karachi`) while `received:` stays
UTC. Today `action_filename()` uses the UTC date, so between 00:00–05:00 PKT items
file under *yesterday*. Marked in `schema.py` with a `ponytail:` comment.
**S2 is knowingly out of contract on this line until Wave 2** — flagged here so it is
a scheduled deviation, not a silent one.

## Two more S2 is carrying (not in the review)

**C1 — `InboxWatcher` still keys its seen-store on filename.** D3 fixed finance
because money was at stake; the same blindness exists for file drops (re-dropping a
changed `scan.pdf` is ignored; the review's D12 overlaps). Lower severity — no
duplicate money rows — but it is the same defect class and should die with D12.

**C2 — `_append_to_table` normalises CRLF → LF.** Listed as a Tier 3 nit, but it got
sharper: the ledger is now rewritten whole (atomically) rather than appended, so on a
CRLF file every import rewrites every line. Cosmetically invisible in Obsidian, ugly
in a git diff. Two-line fix (detect the dominant terminator, join with it) — bundled
into Wave 2 rather than done now to respect the Tier-1-only scope.

## RULING NEEDED (one, low stakes)

`BaseWatcher.make_seen()` writes the corrupt-state alert as
`type: manual, source: <the watcher>`. Schema A's `type` enum has no value meaning
"the machinery itself needs attention", and `manual` is the closest fit. If S0 would
rather add a `system` type to the enum, say so and S2 will switch — either way it
should be decided before S3/S4 invent their own convention.

— S2 Sentinel, 2026-07-26
