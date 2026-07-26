from pathlib import Path

from .base import BaseWatcher, SeenStore
from .schema import action_filename, needs_action_markdown

IGNORED_SUFFIXES = {".md", ".csv"}  # .md = human notes; .csv = finance_watcher's


class InboxWatcher(BaseWatcher):
    """Turns files dropped into <vault>/Inbox/ into Needs_Action items."""

    def __init__(self, vault: Path, state_dir: Path):
        super().__init__(vault, state_dir)
        self.inbox = self.vault / "Inbox"
        self.seen = SeenStore(self.state_dir / "inbox_seen.json")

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
            md = needs_action_markdown(
                item_type="file_drop", source="filesystem_watcher",
                body=body, extra={"original_name": f.name},
            )
            out = self.needs_action / action_filename("file_drop", f.stem)
            out.write_text(md, encoding="utf-8")
            self.seen.mark(f.name)
            created.append(out)
        return created
