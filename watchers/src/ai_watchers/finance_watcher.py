import csv
import os
from pathlib import Path

from .base import BaseWatcher, SeenStore
from .schema import action_filename, needs_action_markdown

REQUIRED_COLS = {"Date", "Description", "Amount"}


class FinanceWatcher(BaseWatcher):
    """Parses bank CSVs dropped in Inbox/ into the monthly ledger."""

    def __init__(self, vault: Path, state_dir: Path,
                 flag_threshold: float | None = None):
        super().__init__(vault, state_dir)
        self.inbox = self.vault / "Inbox"
        self.ledger = self.vault / "Accounting" / "Current_Month.md"
        self.seen = SeenStore(self.state_dir / "finance_seen.json")
        self.flag_threshold = (
            flag_threshold if flag_threshold is not None
            else float(os.getenv("FLAG_THRESHOLD_USD", "100"))
        )

    def check_once(self) -> list[Path]:
        created: list[Path] = []
        for f in sorted(self.inbox.glob("*.csv")):
            if self.seen.is_seen(f.name):
                continue
            created.append(self._process(f))
            self.seen.mark(f.name)
        return created

    def _append_to_table(self, rows: list[str]) -> None:
        """Insert rows after the LAST table line, not at end of file — the
        ledger has explanatory prose below the table, and rows appended past
        it stop rendering as part of the table in Obsidian."""
        existing = self.ledger.read_text(encoding="utf-8").splitlines()
        last_table_line = max(
            (i for i, ln in enumerate(existing) if ln.lstrip().startswith("|")),
            default=len(existing) - 1,
        )
        merged = existing[:last_table_line + 1] + rows + existing[last_table_line + 1:]
        self.ledger.write_text("\n".join(merged) + "\n", encoding="utf-8")

    def _process(self, csv_path: Path) -> Path:
        try:
            with csv_path.open(newline="", encoding="utf-8-sig") as fh:
                reader = csv.DictReader(fh)
                if not REQUIRED_COLS.issubset(reader.fieldnames or []):
                    raise ValueError(
                        f"CSV needs columns {sorted(REQUIRED_COLS)}, "
                        f"got {reader.fieldnames}")
                rows = [(r["Date"], r["Description"], float(r["Amount"]))
                        for r in reader]          # bad numbers quarantine too
        except Exception as exc:  # noqa: BLE001 — ANY bad CSV quarantines, never crashes
            body = (f"## Malformed bank CSV\n\n`Inbox/{csv_path.name}` could not "
                    f"be parsed: {exc}\n\n- [ ] Check the file format "
                    f"(expected columns: Date, Description, Amount)\n")
            md = needs_action_markdown(item_type="finance",
                                       source="finance_watcher", body=body,
                                       priority="high",
                                       extra={"csv_file": csv_path.name})
            out = self.needs_action / action_filename("finance", csv_path.stem)
            out.write_text(md, encoding="utf-8")
            return out

        flagged = 0
        lines = []
        for date, desc, amount in rows:
            flag = "⚠️" if abs(amount) > self.flag_threshold else ""
            if flag:
                flagged += 1
            lines.append(f"| {date} | {desc} | {amount:.2f} |  | {flag} |")
        self._append_to_table(lines)

        body = (f"## Bank CSV imported\n\n`{csv_path.name}`: {len(rows)} "
                f"transactions, {flagged} flagged over "
                f"${self.flag_threshold:.0f}.\n\n## Suggested Actions\n"
                f"- [ ] Review flagged transactions in Accounting/Current_Month.md\n")
        md = needs_action_markdown(item_type="finance", source="finance_watcher",
                                   body=body, extra={"csv_file": csv_path.name})
        out = self.needs_action / action_filename("finance", csv_path.stem)
        out.write_text(md, encoding="utf-8")
        return out
