<#
.SYNOPSIS
    Register (or remove) the AI Employee's Windows Task Scheduler jobs.

.DESCRIPTION
    Installs two scheduled tasks from the XML templates beside this script:

      "AI Employee Loop"      every 10 minutes from logon - one orchestrator tick
      "AI Employee Briefing"  08:00 daily - summarise yesterday into Briefings/

    The XMLs are templates: __REPO_ROOT__, __UV__, __CLAUDE__ and __USERID__ are
    substituted here, so nothing machine-specific is committed and the same files
    work later on the Platinum cloud VM.

    Idempotent: re-running overwrites the existing tasks rather than duplicating
    them. Safe to run as often as you like.

    NOTE: this file is deliberately pure ASCII. Windows PowerShell 5.1 reads .ps1
    as ANSI unless there is a UTF-8 BOM, so a stray em-dash in a string becomes a
    parser error. Keep it ASCII.

.PARAMETER Unregister
    Remove both tasks instead of installing them.

.PARAMETER WhatIfOnly
    Print the resolved paths and the substituted XML without touching Task
    Scheduler. Use this first if you want to see exactly what would be installed.

.EXAMPLE
    .\scripts\Register-AIEmployee.ps1
    .\scripts\Register-AIEmployee.ps1 -WhatIfOnly
    .\scripts\Register-AIEmployee.ps1 -Unregister
#>
[CmdletBinding()]
param(
    [switch]$Unregister,
    [switch]$WhatIfOnly
)

$ErrorActionPreference = 'Stop'

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot  = Split-Path -Parent $ScriptDir

$Tasks = @(
    @{ Name = 'AI Employee Loop';     Xml = Join-Path $ScriptDir 'ai-employee-loop.xml' }
    @{ Name = 'AI Employee Briefing'; Xml = Join-Path $ScriptDir 'ai-employee-briefing.xml' }
)

# ---- Unregister -------------------------------------------------------------

if ($Unregister) {
    foreach ($task in $Tasks) {
        $existing = Get-ScheduledTask -TaskName $task.Name -ErrorAction SilentlyContinue
        if ($null -eq $existing) {
            Write-Output "  not present : $($task.Name)"
            continue
        }
        Unregister-ScheduledTask -TaskName $task.Name -Confirm:$false
        Write-Output "  removed     : $($task.Name)"
    }
    Write-Output ''
    Write-Output 'AI Employee scheduling removed. The vault and all code are untouched.'
    return
}

# ---- Resolve what the templates need ----------------------------------------

function Resolve-Tool {
    param([string]$Name)
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    if ($null -eq $cmd) {
        throw "Could not find '$Name' on PATH. Install it, or open a new terminal so PATH is refreshed, then re-run."
    }
    return $cmd.Source
}

$UvPath     = Resolve-Tool 'uv'
$ClaudePath = Resolve-Tool 'claude'
$UserId     = "$env:USERDOMAIN\$env:USERNAME"

# Sanity: the vault IS the GUI. If it is missing, these tasks would run and
# quietly do nothing every 10 minutes, which looks identical to working.
$VaultPath = Join-Path $RepoRoot 'AI_Employee_Vault'
if (-not (Test-Path $VaultPath)) {
    throw "Vault not found at $VaultPath - refusing to schedule a loop with nothing to watch."
}

Write-Output 'Resolved:'
Write-Output "  repo root : $RepoRoot"
Write-Output "  uv        : $UvPath"
Write-Output "  claude    : $ClaudePath"
Write-Output "  run as    : $UserId"
Write-Output ''

# ---- Register ---------------------------------------------------------------

foreach ($task in $Tasks) {
    if (-not (Test-Path $task.Xml)) {
        throw "Missing template: $($task.Xml)"
    }

    # -Encoding UTF8 matters: the XMLs are UTF-8 and Get-Content defaults to ANSI
    # here, which turns every em-dash into mojibake inside the task description.
    $xml = (Get-Content -Path $task.Xml -Raw -Encoding UTF8)
    $xml = $xml -replace '__REPO_ROOT__', [System.Security.SecurityElement]::Escape($RepoRoot)
    $xml = $xml -replace '__UV__',        [System.Security.SecurityElement]::Escape($UvPath)
    $xml = $xml -replace '__CLAUDE__',    [System.Security.SecurityElement]::Escape($ClaudePath)
    $xml = $xml -replace '__USERID__',    [System.Security.SecurityElement]::Escape($UserId)

    if ($xml -match '__[A-Z_]+__') {
        throw "Unsubstituted placeholder left in $($task.Xml): $($Matches[0])"
    }

    # The files on disk are honestly UTF-8, but -Xml takes a .NET string, which IS
    # UTF-16. Task Scheduler reads the declaration, sees a mismatch with the bytes
    # it was handed, and fails with "unable to switch the encoding". Retag the
    # in-memory copy only; the file on disk stays correct.
    $xml = $xml -replace '(<\?xml[^>]*encoding=")UTF-8(")', '${1}UTF-16${2}'

    if ($WhatIfOnly) {
        Write-Output "----- would register: $($task.Name) -----"
        Write-Output $xml
        Write-Output ''
        continue
    }

    # -Force overwrites an existing task of the same name: that is what makes
    # re-running this script idempotent instead of duplicating jobs.
    Register-ScheduledTask -TaskName $task.Name -Xml $xml -Force -ErrorAction Stop | Out-Null

    # Verify rather than assume. Register-ScheduledTask surfaces XML errors as
    # non-terminating CIM errors that sail straight past $ErrorActionPreference,
    # so an unchecked "registered" line here would report success for a task that
    # does not exist.
    if ($null -eq (Get-ScheduledTask -TaskName $task.Name -ErrorAction SilentlyContinue)) {
        throw "Register-ScheduledTask reported no error but '$($task.Name)' does not exist."
    }
    Write-Output "  registered  : $($task.Name)"
}

if ($WhatIfOnly) {
    Write-Output 'Dry run only - nothing was registered.'
    return
}

Write-Output ''
Write-Output 'Registered. Verify with:'
Write-Output '  Get-ScheduledTask -TaskName "AI Employee *" | Format-Table TaskName, State'
Write-Output '  Start-ScheduledTask -TaskName "AI Employee Loop"     # force one run now'
Write-Output '  Get-ScheduledTaskInfo -TaskName "AI Employee Loop"   # last run time + result'
Write-Output ''
Write-Output 'Then read AI_Employee_Vault/Logs/<today>.json for what it did.'
