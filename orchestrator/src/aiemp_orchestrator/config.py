"""Orchestrator settings, re-read from the environment on every call.

Names and defaults come from `.env.example` (env-vars.md v2 is the contract); every
read goes through `vaultio.core.env`, so a variable set to "" counts as absent and
`.env.example`'s blanks fall back instead of crashing.

No caching, by design. S2's D11 finding was that snapshotting configuration at
construction makes a running process blind to the world changing under it. A tick
that re-reads costs one `os.getenv` and lets Mustafa edit `.env` without a restart.
"""

import os
import warnings
from dataclasses import dataclass
from pathlib import Path

from vaultio.core import env, vault_path


@dataclass(frozen=True, slots=True)
class Settings:
    vault: Path
    poll_seconds: int
    claude_bin: str
    max_ralph_iterations: int
    dry_run: bool


def _positive_int(name: str, default: int) -> int:
    """Read a positive int, warning and falling back on anything unusable.

    Falling back beats raising: a typo in `.env` should not stop an unattended loop
    that Task Scheduler will simply re-run into the same crash every 10 minutes.
    It warns rather than defaulting silently, so the typo is visible in the log.
    """
    raw = env(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        warnings.warn(f"{name}={raw!r} is not an integer; using {default}",
                      RuntimeWarning, stacklevel=3)
        return default
    if value <= 0:
        # 0 means "spin with no delay" or "never iterate" — a busy loop and a
        # disabled safety cap respectively. Neither is ever what someone meant.
        warnings.warn(f"{name}={value} must be positive; using {default}",
                      RuntimeWarning, stacklevel=3)
        return default
    return value


def _dry_run() -> bool:
    """DRY_RUN is the switch between "wrote a log line" and "sent a real email".

    Only a literal `false` disarms it. `0`, `no` and `off` all read to a human as
    "not a dry run", which is exactly why they must not work here: the sole way to
    let this system touch the network is to type `false` and mean it. Typos, empty
    values and anything unrecognised stay safe (env-vars.md: lowercase true/false,
    DRY_RUN defaults true everywhere).
    """
    return (env("DRY_RUN", "true") or "true").strip().lower() != "false"


def child_env() -> dict[str, str]:
    """The environment to hand a `uv run` child — ours, minus `VIRTUAL_ENV`.

    The orchestrator runs inside its own venv, so every child inherits
    `VIRTUAL_ENV=orchestrator\\.venv` and uv prints:

        warning: `VIRTUAL_ENV=orchestrator\\.venv` does not match the project
        environment path `watchers\\.venv` and will be ignored

    uv does the right thing anyway, but that warning lands in the unattended log on
    every single tick, and a log where the normal state is "one warning" is a log
    where the abnormal state is invisible.
    """
    return {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}


def settings() -> Settings:
    return Settings(
        vault=vault_path(),
        poll_seconds=_positive_int("POLL_SECONDS", 20),
        claude_bin=env("CLAUDE_BIN", "claude"),
        max_ralph_iterations=_positive_int("MAX_RALPH_ITERATIONS", 10),
        dry_run=_dry_run(),
    )
