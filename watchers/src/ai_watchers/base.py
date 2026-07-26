import json
import logging
import time
from abc import ABC, abstractmethod
from pathlib import Path

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(name)s %(levelname)s %(message)s")


class SeenStore:
    """Tiny JSON-backed set so watchers never double-report an event."""

    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._seen: set[str] = set()
        if self.path.exists():
            self._seen = set(json.loads(self.path.read_text() or "[]"))

    def is_seen(self, key: str) -> bool:
        return key in self._seen

    def mark(self, key: str) -> None:
        self._seen.add(key)
        self.path.write_text(json.dumps(sorted(self._seen)))


class BaseWatcher(ABC):
    def __init__(self, vault: Path, state_dir: Path):
        self.vault = Path(vault)
        self.needs_action = self.vault / "Needs_Action"
        self.state_dir = Path(state_dir)
        self.log = logging.getLogger(self.__class__.__name__)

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
            except Exception:  # daemon must survive anything transient
                self.log.exception("check_once failed; continuing")
            time.sleep(interval_s)
