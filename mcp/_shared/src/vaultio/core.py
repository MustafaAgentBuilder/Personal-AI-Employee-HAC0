"""Shared vault I/O for every MCP package and the orchestrator.

Durability rules: specs/contracts/vault-folders.md. Env rules: env-vars.md v2.
Every MCP package and S4's executor import from here, so the vault is written
one way by one implementation rather than four similar ones.
"""
import json
import os
import warnings
from datetime import UTC, datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv

_LOADED = False
_TZ_WARNED = False


def repo_root() -> Path:
    """Anchor every relative path on the repo, never on the CWD: MCP packages
    run from mcp/<name>/ but must reach the same secrets/ and vault as watchers."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "CLAUDE.md").exists():
            return parent
    raise RuntimeError("repo root (CLAUDE.md) not found above " + str(here))


def _ensure_env() -> None:
    global _LOADED
    if not _LOADED:
        load_dotenv(repo_root() / ".env")     # process env still wins (env-vars.md)
        _LOADED = True


def env(name: str, default: str | None = None) -> str | None:
    """Read an env var. A variable set to "" counts as ABSENT (env-vars.md v2).

    `.env.example` ships blank values and `Path("")` resolves to the repo root —
    a directory that exists — so a naive presence check wrongly passes.
    """
    _ensure_env()
    value = os.getenv(name)
    return default if value is None or not value.strip() else value.strip()


def _resolve(value: str) -> Path:
    p = Path(value)
    return p if p.is_absolute() else repo_root() / p


def vault_path() -> Path:
    v = _resolve(env("VAULT_PATH", "AI_Employee_Vault"))
    if not v.is_dir():
        raise RuntimeError(f"vault not found at {v}")
    return v


def secret_path(env_name: str, default: str) -> Path:
    """Secrets are referenced by *_PATH only; the value never enters .env or a log."""
    return _resolve(env(env_name, default))


def atomic_write(path: Path, text: str) -> None:
    """Durability rule 1: .tmp + flush + fsync + os.replace, so a crash never
    leaves a truncated vault file or a torn JSON state file behind."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Minimal schema-C reader: `key: value` lines between the first two `---`.

    Deliberately not a YAML parser — schema C is a flat string map, and pulling in
    a YAML engine to read it would mean a full parser (anchors, tags, type coercion)
    deciding what a *warrant* says. Fewer moving parts on the authorisation path.

    Lives here rather than in one package because a warrant is parsed twice on the
    way to a send — once by the orchestrator validating it, once by the MCP CLI
    executing it. Two copies drift, and drift between those two readers means a file
    one door accepts and the other refuses. That is a security bug, not duplication.

    The BOM strip is not cosmetic. Windows editors and PowerShell 5.1's
    `-Encoding utf8` prefix U+FEFF, which makes the opening `---` not equal `---`,
    which makes a good warrant parse as "no frontmatter at all". Found live by S4:
    a human-approved send was rejected for `type=None`.
    """
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    fields: dict[str, str] = {}
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return fields, "\n".join(lines[i + 1:]).strip()
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        key, sep, value = stripped.partition(":")
        if sep:
            fields[key.strip()] = value.strip().strip("'\"")
    return {}, text          # unterminated frontmatter: treat as no warrant


def local_now() -> datetime:
    """Now in the configured TZ — governs user-facing dates only (env-vars.md).

    Windows ships no IANA tz database, so ZoneInfo("Asia/Karachi") raises unless
    the `tzdata` wheel is installed (approved, Constitution v1.6.0 — it is a
    declared dependency of this package). The fallback is kept for a venv that was
    not synced, and warns once: falling back to UTC *silently* is exactly the D13
    bug S2 flagged, and a wrong date nobody is told about is worse than a loud one.
    """
    global _TZ_WARNED
    tz_name = env("TZ", "UTC")
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo(tz_name))
    except (KeyError, ValueError, OSError) as exc:   # ZoneInfoNotFoundError is a KeyError
        if not _TZ_WARNED:
            _TZ_WARNED = True
            warnings.warn(
                f"TZ={tz_name!r} unavailable ({exc}); dating vault files in UTC. "
                "Run `uv sync` — `tzdata` is a declared dependency of vaultio.",
                RuntimeWarning, stacklevel=2,
            )
        return datetime.now(UTC)


_local_now = local_now   # pre-v1.6.0 name; S4 imports it. Drop after Wave 2 closes.


def _today_log() -> Path:
    log_dir = vault_path() / "Logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir / f"{local_now().date().isoformat()}.json"


def audit(action_type: str, target: str, parameters: dict | None = None, *,
          approval_status: str = "n/a", approved_by: str = "n/a",
          dry_run: bool = True, result: str = "success",
          error: str | None = None, actor: str = "mcp") -> None:
    """Append exactly one schema-D line. Append-only: never rewrite the file.

    Called for every action — success, refusal and failure alike. A refusal is
    logged `result: "failure"` with the reason in `error`, because a rate-limit
    stop that logs "success" would make the limit invisible in the audit trail.
    """
    entry = {
        "timestamp": datetime.now(UTC).isoformat(timespec="seconds")
                                      .replace("+00:00", "Z"),
        "action_type": action_type,
        "actor": actor,
        "target": target,
        "parameters": parameters or {},
        "approval_status": approval_status,
        "approved_by": approved_by,
        "dry_run": dry_run,
        "result": result,
        "error": error,
    }
    with _today_log().open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def count_recent_actions(action_type: str, within_seconds: int) -> int:
    """Count successful REAL actions of a type in the window — the rate-limit source.

    Reads the audit log rather than an in-memory counter so the limit survives a
    restart: a crashed-and-relaunched executor must not get a fresh quota.
    Only the last two day-files are scanned; any window we enforce is <= 24h.

    Dry runs are excluded (S0 ruling, Constitution v1.6.0): the limit means "≤10
    emails actually left this machine", and a rehearsal sends nothing. Counting
    them let a dry-run demo lock out real sends for an hour. A line with no
    `dry_run` key still counts, so an unrecognised entry errs toward refusing.
    """
    cutoff = datetime.now(UTC) - timedelta(seconds=within_seconds)
    total = 0
    for log in sorted((vault_path() / "Logs").glob("*.json"))[-2:]:
        for line in log.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue          # a torn line must not hide the rest of the day
            if entry.get("action_type") != action_type:
                continue
            if entry.get("result") != "success":
                continue
            if entry.get("dry_run"):
                continue          # a rehearsal sent nothing; it consumes no quota
            try:
                ts = datetime.fromisoformat(entry["timestamp"])   # 3.11+ parses "Z"
            except (KeyError, ValueError):
                continue
            if ts > cutoff:
                total += 1
    return total
