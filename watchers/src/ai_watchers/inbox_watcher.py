from pathlib import Path

from .base import BaseWatcher
from .schema import action_filename

IGNORED_SUFFIXES = {".md", ".csv"}  # .md = human notes; .csv = finance_watcher's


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

    def check_once(self) -> list[Path]:
        created: list[Path] = []
        for f in sorted(self.inbox.iterdir()):
            if not f.is_file() or f.suffix.lower() in IGNORED_SUFFIXES:
                continue
            if f.name == ".gitkeep" or self.seen.is_seen(f.name):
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
            self.seen.mark(f.name)
            created.append(out)
        return created
