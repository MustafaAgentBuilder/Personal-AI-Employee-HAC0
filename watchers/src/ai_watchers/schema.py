"""Single source of truth for schema A (specs/contracts/vault-folders.md)."""
import hashlib
import os
import re
from datetime import UTC, datetime
from itertools import count
from pathlib import Path

VALID_TYPES = {"email", "whatsapp", "file_drop", "finance", "manual"}


def find_repo_root() -> Path:
    p = Path(__file__).resolve()
    for parent in p.parents:
        if (parent / "CLAUDE.md").exists():
            return parent
    raise RuntimeError("repo root (CLAUDE.md) not found above " + str(p))


def env_str(name: str, default: str) -> str:
    """Read an env var treating blank as absent (env-vars.md v2).

    `.env.example` ships variables with empty values, and `os.getenv` returns
    `""` for those — which `Path("")` turns into the repo root, a directory that
    exists, so presence checks wrongly pass.
    """
    value = os.getenv(name)
    return default if value is None or not value.strip() else value.strip()


def repo_relative(env_name: str, default: str) -> Path:
    """Resolve a *_PATH env var. Per specs/contracts/env-vars.md these are
    repo-root-relative, NOT cwd-relative — watchers run from watchers/."""
    p = Path(env_str(env_name, default))
    return p if p.is_absolute() else find_repo_root() / p


def vault_path() -> Path:
    v = repo_relative("VAULT_PATH", "AI_Employee_Vault")
    if not v.is_dir():
        raise RuntimeError(f"vault not found at {v}")
    return v


def atomic_write(path: Path, text: str) -> None:
    """Durability rule 1: never leave a truncated vault or state file behind."""
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def file_digest(path: Path) -> str:
    """Content identity for dedupe (Durability rule 3). Banks reuse
    `statement.csv` monthly and browsers emit `statement (1).csv` for the same
    bytes — only the content can tell those apart."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def escape_cell(text: str) -> str:
    """Durability rule 4: make a value safe inside a markdown table cell.
    A raw bank memo containing `|` shifts every column; an embedded newline
    terminates the table permanently."""
    return " ".join(str(text).replace("|", r"\|").split())


def unique_path(directory: Path, filename: str) -> Path:
    """Schema A uniqueness: never write onto an existing action item.
    `report.pdf` and `report.docx` used to collapse into one file."""
    candidate = directory / filename
    if not candidate.exists():
        return candidate
    stem, suffix = candidate.stem, candidate.suffix
    for n in count(2):
        candidate = directory / f"{stem}_{n}{suffix}"
        if not candidate.exists():
            return candidate
    raise AssertionError("unreachable")  # pragma: no cover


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
    # ponytail: date is UTC, but the contract wants the configured TZ (D13).
    # Deferred to Wave 2 with the rest of the TZ work, per S0's tiering.
    when = when or datetime.now(UTC)
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", slug)[:60]
    return f"{item_type.upper()}_{safe}_{when.date().isoformat()}.md"
