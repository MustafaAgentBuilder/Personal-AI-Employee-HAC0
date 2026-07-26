"""Single source of truth for schema A (specs/contracts/vault-folders.md)."""
import os
import re
from datetime import UTC, datetime
from pathlib import Path

VALID_TYPES = {"email", "whatsapp", "file_drop", "finance", "manual"}


def find_repo_root() -> Path:
    p = Path(__file__).resolve()
    for parent in p.parents:
        if (parent / "CLAUDE.md").exists():
            return parent
    raise RuntimeError("repo root (CLAUDE.md) not found above " + str(p))


def repo_relative(env_name: str, default: str) -> Path:
    """Resolve a *_PATH env var. Per specs/contracts/env-vars.md these are
    repo-root-relative, NOT cwd-relative — watchers run from watchers/."""
    raw = os.getenv(env_name, default)
    p = Path(raw)
    return p if p.is_absolute() else find_repo_root() / p


def vault_path() -> Path:
    v = repo_relative("VAULT_PATH", "AI_Employee_Vault")
    if not v.is_dir():
        raise RuntimeError(f"vault not found at {v}")
    return v


def _now() -> str:
    return datetime.now(UTC).isoformat()


def needs_action_markdown(*, item_type: str, source: str, body: str,
                          priority: str = "normal",
                          extra: dict[str, str] | None = None) -> str:
    if item_type not in VALID_TYPES:
        raise ValueError(f"unknown item type: {item_type!r}")
    lines = [
        "---",
        f"type: {item_type}",
        f"source: {source}",
        f"received: {_now()}",
        f"priority: {priority}",
        "status: pending",
    ]
    for k, v in (extra or {}).items():
        lines.append(f"{k}: {v}")
    lines += ["---", "", body.rstrip(), ""]
    return "\n".join(lines)


def action_filename(item_type: str, slug: str, when: datetime | None = None) -> str:
    when = when or datetime.now(UTC)
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", slug)[:60]
    return f"{item_type.upper()}_{safe}_{when.date().isoformat()}.md"
