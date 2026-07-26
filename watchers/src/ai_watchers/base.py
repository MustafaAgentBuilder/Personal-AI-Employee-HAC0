import json
import logging
import os
import time
from abc import ABC, abstractmethod
from pathlib import Path

from .schema import (
    action_filename,
    atomic_write,
    needs_action_markdown,
    unique_path,
)

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(name)s %(levelname)s %(message)s")


class SeenStore:
    """Tiny JSON-backed set so watchers never double-report an event.

    Writes are atomic (Durability rule 1) and a damaged store self-heals: a
    torn or zero-byte file is quarantined rather than crashing the process at
    construction, which used to kill the scheduled task permanently.
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.corrupt_backup: Path | None = None
        self.log = logging.getLogger("SeenStore")
        self._seen: set[str] = self._load() if self.path.exists() else set()
        self._mtime = self._disk_mtime()

    def _disk_mtime(self) -> int | None:
        try:
            return self.path.stat().st_mtime_ns
        except OSError:
            return None

    def _load(self) -> set[str]:
        try:
            raw = self.path.read_text(encoding="utf-8")
            if not raw.strip():
                # Indistinguishable from a truncated write — and treating it as
                # "nothing seen" silently re-imports every CSV. Assume the worst.
                raise ValueError("state file is empty")
            data = json.loads(raw)
            if not isinstance(data, list):
                # ValueError, not TypeError: this is corrupt *data*, and the
                # handler below deliberately catches it as such.
                raise ValueError(f"expected a JSON list, got {type(data).__name__}")  # noqa: TRY004
            return {str(k) for k in data}
        except (ValueError, OSError) as exc:
            self.corrupt_backup = self.path.with_name(self.path.name + ".corrupt")
            try:
                os.replace(self.path, self.corrupt_backup)
            except OSError:                    # pragma: no cover - best effort
                self.corrupt_backup = None
            self.log.error("state store %s unreadable (%s) — starting empty; "
                           "previously-seen items may be re-reported once",
                           self.path.name, exc)
            return set()

    def is_seen(self, key: str) -> bool:
        return key in self._seen

    def mark(self, key: str) -> None:
        if self._disk_mtime() != self._mtime:
            # Someone changed the file under us — most often a human deleting it
            # to force reprocessing. Writing our in-memory set would silently
            # undo that, so adopt what is on disk now.
            self._seen = self._load() if self.path.exists() else set()
        self._seen.add(key)
        atomic_write(self.path, json.dumps(sorted(self._seen)))
        self._mtime = self._disk_mtime()


class BaseWatcher(ABC):
    SOURCE = "user"          # schema-A `source` value; subclasses override
    SETTLE_SECONDS = 3.0     # quiet period before a dropped file is trusted

    def __init__(self, vault: Path, state_dir: Path):
        self.vault = Path(vault)
        self.needs_action = self.vault / "Needs_Action"
        self.state_dir = Path(state_dir)
        self.log = logging.getLogger(self.__class__.__name__)
        self._settle: dict[str, tuple[int, int]] = {}

    def settled(self, path: Path) -> bool:
        """True once a file has stopped changing. A 40 MB copy still in flight
        reports a partial size — and hashing it yields the hash of a fragment.

        Settled means either we saw identical (size, mtime) on a previous poll,
        or nothing has touched it for SETTLE_SECONDS.
        """
        try:
            stat = path.stat()
        except OSError:
            return False
        now = (stat.st_size, stat.st_mtime_ns)
        previous = self._settle.get(path.name)
        self._settle[path.name] = now
        if previous == now:
            return True
        # ponytail: wall-clock quiet period, so --once works on a file dropped
        # a moment ago. A copy that stalls longer than this slips through;
        # upgrade to a size-growth check if that ever bites.
        return (time.time() - stat.st_mtime) >= self.SETTLE_SECONDS

    def write_item(self, *, item_type: str, slug: str, body: str,
                   priority: str = "normal",
                   extra: dict[str, str] | None = None) -> Path:
        """The ONLY way a watcher creates an action item, so the Schema A
        uniqueness rule holds for every producer rather than per call site."""
        md = needs_action_markdown(item_type=item_type, source=self.SOURCE,
                                   body=body, priority=priority, extra=extra)
        out = unique_path(self.needs_action, action_filename(item_type, slug))
        out.write_text(md, encoding="utf-8")
        return out

    def make_seen(self, name: str) -> SeenStore:
        """Open a state store, surfacing corruption to the human instead of
        letting it pass as 'nothing seen yet'."""
        store = SeenStore(self.state_dir / name)
        if store.corrupt_backup:
            self.write_item(
                item_type="system", slug=f"corrupt_state_{name}", priority="high",
                body=(f"## Watcher state file was damaged\n\n"
                      f"`{store.path}` could not be read and was quarantined to "
                      f"`{store.corrupt_backup.name}`. {self.__class__.__name__} "
                      f"restarted with an empty memory.\n\n"
                      f"Most likely the process was killed mid-write.\n\n"
                      f"## Suggested Actions\n"
                      f"- [ ] Expect items already handled to be reported once more\n"
                      f"- [ ] Check `Accounting/Current_Month.md` for duplicate rows\n"),
                extra={"state_file": store.path.name},
            )
        return store

    @abstractmethod
    def check_once(self) -> list[Path]:
        """One poll. Returns list of action-item files created."""

    def run(self, interval_s: int = 30) -> None:
        self.log.info("starting, interval=%ss", interval_s)
        while True:
            try:
                created = self.check_once()
                for f in created:
                    self.log.info("created %s", f.name)
            except Exception:  # a daemon must survive transients
                self.log.exception("check_once failed; continuing")
            time.sleep(interval_s)
