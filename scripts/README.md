# `scripts/` — making the AI Employee run without anyone at the keyboard

Owner: **S4 Engine**. Everything here is Windows Task Scheduler plumbing.

If you have never used Task Scheduler: it is the built-in Windows service that runs
programs on a schedule. Nothing here installs software or runs as administrator —
these tasks run as *you*, with your normal permissions, and they only ever touch
this repo.

## What gets installed

| Task name | When | What it does |
|---|---|---|
| `AI Employee Loop` | at logon, then every 10 minutes | One orchestrator tick: run the watchers, wake Claude if there is pending work, then execute any warrant you approved. |
| `AI Employee Briefing` | 08:00 daily | Wakes Claude to summarise yesterday's audit log into `AI_Employee_Vault/Briefings/`. |

Both are capped at 30 minutes (`ExecutionTimeLimit`), never wake a sleeping machine
(`WakeToRun` off), and run on battery as happily as on mains (`DisallowStartIfOnBatteries`
off). If one run is still going when the next is due, the new one is skipped rather
than stacked (`MultipleInstancesPolicy: IgnoreNew`).

## Register

From the repo root, in a normal (non-admin) PowerShell:

```powershell
.\scripts\Register-AIEmployee.ps1
```

Want to see exactly what it would install first, without touching anything?

```powershell
.\scripts\Register-AIEmployee.ps1 -WhatIfOnly
```

Re-running the registration is safe: it overwrites the two tasks rather than
creating duplicates. Run it again any time you move the repo or reinstall `uv`.

### ⚠️ The loop starts at your **next** logon, not at registration

`AI Employee Loop` hangs off a logon trigger, and you are already logged in when you
register it — so Windows shows it as `Ready` with **no next run time** until you sign
out and back in (or reboot). That is the trigger doing exactly what it says; it is not
a broken registration.

Until then, run a tick yourself whenever you want one:

```powershell
Start-ScheduledTask -TaskName "AI Employee Loop"
```

**Worth knowing before you reboot:** once the loop is live it wakes Claude every 10
minutes whenever anything is sitting in `Needs_Action/`, and each wake is a real
`claude -p` session that costs tokens. An empty queue costs nothing — the orchestrator
does not wake Claude when there is no work — but a busy inbox will keep it busy. To
pause the loop without unregistering anything:

```powershell
Disable-ScheduledTask -TaskName "AI Employee Loop"    # and Enable- to resume
```

The briefing task is once a day and cheap; there is no reason to disable that one.

## Verify

```powershell
# Are they there?
Get-ScheduledTask -TaskName "AI Employee *" | Format-Table TaskName, State

# Force one run right now instead of waiting 10 minutes
Start-ScheduledTask -TaskName "AI Employee Loop"

# Did it run, and what did it return? (LastTaskResult 0 = success)
Get-ScheduledTaskInfo -TaskName "AI Employee Loop" | Format-List LastRunTime, LastTaskResult
```

Then read what it actually *did*:

```powershell
Get-Content AI_Employee_Vault\Logs\$(Get-Date -Format 'yyyy-MM-dd').json -Tail 20
```

Every line in that file is one audited action (schema D in
`specs/contracts/vault-folders.md`). A scheduled run that found nothing to do writes
nothing — that is normal, not a failure. `LastTaskResult: 0` with no new log lines
means "checked, nothing needed."

You can also watch it in the GUI: press `Win+R`, type `taskschd.msc`, and look under
**Task Scheduler Library**. The **History** tab of each task shows every fire.

## Unregister

```powershell
.\scripts\Register-AIEmployee.ps1 -Unregister
```

Removes both tasks. Your vault, logs and code are untouched — this only stops the
automatic firing. Running it twice is harmless.

## Reading a failure

`LastTaskResult` is the exit code of the command.

| Value | Meaning |
|---|---|
| `0` | Ran fine. |
| `1` | The command itself errored — reproduce it by hand (below) to see why. |
| `0x41301` | Still running right now. |
| `0x41303` | Has never run yet. |

To see the actual error text, run the exact same command the task runs:

```powershell
uv run --project orchestrator python -m aiemp_orchestrator.orchestrator --once
```

## Why the XMLs have `__DOUBLE_UNDERSCORE__` tokens

`ai-employee-loop.xml` and `ai-employee-briefing.xml` are **templates**, not
ready-to-import files. `Register-AIEmployee.ps1` substitutes four values at
registration time — the repo path, the `uv` path, the `claude` path, and your
Windows user — so that no machine-specific path is ever committed to git, and the
same two files work unchanged on the Platinum cloud VM.

Do not import them into Task Scheduler by hand; the placeholders would be taken
literally. The registration script refuses to install a template it failed to fully
substitute.

## Current status (Wave 2)

Registration, force-run, idempotency and unregistration are all verified working
(evidence in `specs/status/S4.md`). The tasks are **not currently registered**,
because `aiemp_orchestrator.orchestrator` does not exist yet — it is blocked on S3's
`mcp/_shared` (`vaultio`) package. A loop registered today would fail every ten
minutes and clutter the Silver gate evidence.

Once S3 lands and Task 3 of `specs/sessions/S4.md` is built, one command turns the
employee on:

```powershell
.\scripts\Register-AIEmployee.ps1
```
