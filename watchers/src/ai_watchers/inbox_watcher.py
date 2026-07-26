from pathlib import Path

from .base import BaseWatcher
from .schema import action_filename, file_digest

# .md = human notes; .csv = finance_watcher's. Partial-download suffixes are
# skipped so a Chrome download produces one item on completion, not two.
IGNORED_SUFFIXES = {".md", ".csv", ".crdownload", ".part", ".tmp", ".partial"}
IGNORED_NAMES = {".gitkeep", "thumbs.db", "desktop.ini", ".ds_store"}
IGNORED_PREFIXES = ("~$",)          # Office lock files


class InboxWatcher(BaseWatcher):
    """Turns files dropped into <vault>/Inbox/ into Needs_Action items."""

    SOURCE = "filesystem_watcher"

    def __init__(self, vault: Path, state_dir: Path):
        super().__init__(vault, state_dir)
        self.inbox = self.vault / "Inbox"
        self.seen = self.make_seen("inbox_seen.json")

    def _item_name_for(self, filename: str) -> str:
        # Slug keeps the extension: `report.pdf` and `report.docx` are different
        # documents and used to collapse onto one filename, destroying the first.
        return action_filename("file_drop", filename)

    @staticmethod
    def _is_junk(f: Path) -> bool:
        name = f.name.lower()      # lower(): BANK.CSV must behave the same on Linux
        return (name in IGNORED_NAMES
                or name.startswith(IGNORED_PREFIXES)
                or f.suffix.lower() in IGNORED_SUFFIXES)

    def check_once(self) -> list[Path]:
        created: list[Path] = []
        for f in sorted(self.inbox.iterdir()):
            if not f.is_file() or self._is_junk(f) or not self.settled(f):
                continue
            try:
                key = file_digest(f)     # identity, not filename — and only
            except OSError as exc:       # after settling, or it hashes a fragment
                self.log.warning("cannot read %s yet (%s)", f.name, exc)
                continue
            if self.seen.is_seen(key):
                continue
            body = (
                f"## New file dropped\n\n"
                f"- Name: `{f.name}`\n"
                f"- Size: {f.stat().st_size} bytes\n"
                f"- Location: `Inbox/{f.name}`\n\n"
                f"## Suggested Actions\n"
                f"- [ ] Decide what this file is for and plan next steps\n"
            )
            out = self.write_item(item_type="file_drop", slug=f.name, body=body,
                                  extra={"original_name": f.name})
            self.seen.mark(key)
            created.append(out)
        return created
