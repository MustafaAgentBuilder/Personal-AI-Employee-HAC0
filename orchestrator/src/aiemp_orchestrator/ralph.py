"""Ralph Wiggum loop state — "keep going until it's actually done".

The orchestrator calls `start()` to name the task it wants finished. On every Stop
event, `.claude/hooks/ralph_stop.py` asks `decide()` whether Claude may exit yet.

Design rule, and the only one that matters here: **every uncertainty allows exit.**
A wrong "allow" costs one wasted run that the next tick picks up again. A wrong
"block" traps a session — including Mustafa's own interactive session — in a loop
replaying a stale prompt with no way out but killing the terminal. The failure modes
are not symmetric, so neither are the defaults.

State lives in `orchestrator/state/ralph.json` — NOT in the vault. It is machine
scratch, not memory, and it must never sync to the cloud VM at Platinum.
"""

import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

STATE_FILE = Path(__file__).resolve().parents[2] / "state" / "ralph.json"

# A run that never called clear() (crash, kill, power loss) leaves its state behind.
# Past this age the state is treated as debris, not as an instruction.
# The orchestrator's own `claude -p` timeout is 900s, so an hour is pure backstop.
STALE_AFTER_SECONDS = 3600


def utcnow_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


# ── state file I/O ───────────────────────────────────────────────────────────

def _write(state: dict) -> None:
    """Atomic replace — a torn ralph.json would read as corrupt on the next Stop
    event and silently disable the loop (vault-folders.md durability rule 1)."""
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_name(STATE_FILE.name + ".tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    os.replace(tmp, STATE_FILE)


def start(task_file: str, prompt: str, max_iterations: int = 10) -> Path:
    """Arm the loop for one task. Overwrites any previous state by design —
    only one task is ever being driven at a time."""
    _write({
        "task_file": task_file,
        "prompt": prompt,
        "max_iterations": int(max_iterations),
        "iteration": 0,
        "started": utcnow_iso(),
    })
    return STATE_FILE


def load_state() -> dict | None:
    """Return the state, or None if it is absent or unreadable for ANY reason.
    None means "nothing to enforce" — the hook then allows exit."""
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return state if isinstance(state, dict) else None


def bump_iteration() -> None:
    """Record that we just fed the prompt back. No state = nothing to count."""
    state = load_state()
    if state is None:
        return
    state["iteration"] = int(state.get("iteration", 0)) + 1
    _write(state)


def clear() -> None:
    """Disarm the loop. The orchestrator calls this after every wake, so a crashed
    run is the only way stale state survives — and STALE_AFTER_SECONDS covers that."""
    STATE_FILE.unlink(missing_ok=True)


# ── the decision ─────────────────────────────────────────────────────────────

def decide(state: dict | None, vault: Path) -> tuple[bool, str]:
    """(should_block, reason). Deterministic given (state, vault contents)."""
    if not state:
        return False, "No Ralph state — nothing to enforce."

    task_file = str(state.get("task_file") or "").strip()
    prompt = str(state.get("prompt") or "").strip()
    if not task_file or not prompt:
        return False, "Ralph state is incomplete — allowing exit rather than looping blind."

    if (vault / "Done" / task_file).exists():
        return False, f"{task_file} reached Done/ — task complete."

    try:
        started = datetime.fromisoformat(str(state.get("started", "")))
        if started.tzinfo is None:
            started = started.replace(tzinfo=UTC)
    except ValueError:
        return False, "Ralph state has an unreadable start time — treating it as debris."

    if datetime.now(UTC) - started > timedelta(seconds=STALE_AFTER_SECONDS):
        return False, f"Ralph state is older than {STALE_AFTER_SECONDS}s — stale, allowing exit."

    try:
        max_iterations = int(state.get("max_iterations", 0))
    except (TypeError, ValueError):
        return False, "Ralph state has an unreadable iteration cap — allowing exit."

    iteration = int(state.get("iteration", 0))
    if max_iterations <= 0 or iteration >= max_iterations:
        return False, (
            f"Hit the iteration cap ({iteration} of {max_iterations}) without "
            f"{task_file} reaching Done/. Stopping so a human can look."
        )

    return True, (
        f"{task_file} has not reached Done/ yet — iteration {iteration + 1} of "
        f"{max_iterations}. Continue where you left off; do not start over.\n\n{prompt}"
    )
