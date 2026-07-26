import csv
import re
from pathlib import Path

from .base import BaseWatcher
from .schema import atomic_write, env_str, escape_cell, file_digest

REQUIRED_COLS = {"Date", "Description", "Amount"}
TABLE_HEADER = "| Date | Description | Amount | Category | Flag |"
TABLE_SEPARATOR = "|---|---|---|---|---|"

# A cell boundary is an unescaped pipe — `\|` is literal text inside a cell.
_CELL_SPLIT = re.compile(r"(?<!\\)\|")
_AMOUNT = re.compile(r"^-?\d+\.\d{2}$")


def _cells(line: str) -> list[str]:
    return [c.strip() for c in _CELL_SPLIT.split(line.strip().strip("|"))]


class FinanceWatcher(BaseWatcher):
    """Parses bank CSVs dropped in Inbox/ into the monthly ledger."""

    SOURCE = "finance_watcher"

    def __init__(self, vault: Path, state_dir: Path,
                 flag_threshold: float | None = None):
        super().__init__(vault, state_dir)
        self.inbox = self.vault / "Inbox"
        self.ledger = self.vault / "Accounting" / "Current_Month.md"
        self.seen = self.make_seen("finance_seen.json")
        self.flag_threshold = (
            flag_threshold if flag_threshold is not None
            else float(env_str("FLAG_THRESHOLD_USD", "100"))
        )

    def _csv_files(self) -> list[Path]:
        # Not glob("*.csv"): that is case-insensitive on Windows but not on the
        # Platinum Linux VM, where BANK.CSV would silently never be seen.
        return sorted(f for f in self.inbox.iterdir()
                      if f.is_file() and f.suffix.lower() == ".csv")

    def check_once(self) -> list[Path]:
        created: list[Path] = []
        for f in self._csv_files():
            if not self.settled(f):       # hash a fragment, dedupe on nothing
                continue
            try:
                key = file_digest(f)      # identity, not filename (rule 3)
            except OSError as exc:
                # Still being copied, or locked. Leave it unclaimed and retry.
                self.log.warning("cannot read %s yet (%s)", f.name, exc)
                continue
            if self.seen.is_seen(key):
                continue
            # CLAIM BEFORE APPLY (Durability rule 2). Accounting is at-most-once:
            # a visible one-time miss beats a row duplicated every 30s forever.
            self.seen.mark(key)
            created.append(self._apply(f))
        return created

    def _apply(self, csv_path: Path) -> Path:
        try:
            rows = self._parse(csv_path)
        except Exception as exc:  # noqa: BLE001 — ANY bad CSV quarantines
            return self.write_item(
                item_type="finance", slug=f"malformed_{csv_path.name}",
                priority="high", extra={"csv_file": csv_path.name},
                body=(f"## Malformed bank CSV\n\n`Inbox/{csv_path.name}` could not "
                      f"be parsed: {exc}\n\n- [ ] Check the file format "
                      f"(expected columns: Date, Description, Amount)\n"))

        try:
            added, skipped, flagged = self._append_to_table(rows)
        except Exception as exc:  # claimed but not applied — must stay visible
            self.log.exception("ledger apply failed for %s", csv_path.name)
            return self.write_item(
                item_type="finance", slug=f"import_failed_{csv_path.name}",
                priority="high", extra={"csv_file": csv_path.name},
                body=(f"## Bank import claimed but NOT applied\n\n"
                      f"`Inbox/{csv_path.name}` was accepted but writing to "
                      f"`Accounting/Current_Month.md` failed: {exc}\n\n"
                      f"No rows were added. The file is marked as processed so it "
                      f"will NOT retry automatically — that is deliberate, because "
                      f"an automatic retry would risk duplicating money rows.\n\n"
                      f"## Suggested Actions\n"
                      f"- [ ] Fix the cause (file locked in Obsidian? disk full?)\n"
                      f"- [ ] Re-run the import manually: delete "
                      f"`watchers/state/finance_seen.json` and re-drop the CSV\n"))

        note = f"{added} new transactions"
        if skipped:
            note += f", {skipped} already in the ledger (skipped)"
        return self.write_item(
            item_type="finance", slug=csv_path.name,
            extra={"csv_file": csv_path.name},
            body=(f"## Bank CSV imported\n\n`{csv_path.name}`: {note}, "
                  f"{flagged} flagged over ${self.flag_threshold:.0f}.\n\n"
                  f"## Suggested Actions\n"
                  f"- [ ] Review flagged transactions in "
                  f"Accounting/Current_Month.md\n"))

    def _parse(self, csv_path: Path) -> list[tuple[str, str, float]]:
        with csv_path.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if not REQUIRED_COLS.issubset(reader.fieldnames or []):
                raise ValueError(f"CSV needs columns {sorted(REQUIRED_COLS)}, "
                                 f"got {reader.fieldnames}")
            return [(r["Date"], r["Description"], float(r["Amount"]))
                    for r in reader]          # bad numbers quarantine too

    def _find_table(self, lines: list[str]) -> tuple[int, int] | None:
        """Locate the transactions table by its header/separator (rule 5), not
        by 'the last line with a pipe' — a summary table added later would
        otherwise swallow every future transaction. Returns (header, last_row)."""
        for i, line in enumerate(lines):
            labels = {c.lower() for c in _cells(line)}
            if not {"date", "description", "amount"} <= labels:
                continue
            sep = i + 1
            if sep >= len(lines) or set(lines[sep].strip()) - set("|-: ") or \
                    "|" not in lines[sep]:
                continue
            end = sep
            while end + 1 < len(lines) and lines[end + 1].lstrip().startswith("|"):
                end += 1
            return i, end
        return None

    def _append_to_table(self, rows: list[tuple[str, str, float]]) -> tuple[int, int, int]:
        """Insert rows into the transactions table. Existing lines are copied
        through untouched — the human owns the Category column and may be
        editing in Obsidian during this poll."""
        # newline="": keep the terminators as they are on disk instead of letting
        # universal-newline translation hide them, so a CRLF ledger stays CRLF
        # and an import doesn't rewrite every line in the file.
        text = self.ledger.read_text(encoding="utf-8", newline="")
        newline = "\r\n" if "\r\n" in text else "\n"
        lines = text.splitlines()
        table = self._find_table(lines)
        if table is None:
            lines += ["", TABLE_HEADER, TABLE_SEPARATOR]
            insert_at, existing = len(lines) - 1, set()
        else:
            start, insert_at = table
            existing = {tuple(c[:3]) for c in
                        (_cells(ln) for ln in lines[start:insert_at + 1])
                        if len(c) >= 3 and _AMOUNT.match(c[2])}

        new_lines, added, skipped, flagged = [], 0, 0, 0
        for date, desc, amount in rows:
            key = (escape_cell(date), escape_cell(desc), f"{amount:.2f}")
            if key in existing:      # same txn from an overlapping export
                skipped += 1
                continue
            existing.add(key)
            flag = "⚠️" if abs(amount) > self.flag_threshold else ""
            flagged += bool(flag)
            added += 1
            new_lines.append(f"| {key[0]} | {key[1]} | {key[2]} |  | {flag} |")

        if new_lines:
            merged = lines[:insert_at + 1] + new_lines + lines[insert_at + 1:]
            atomic_write(self.ledger, newline.join(merged) + newline)
        return added, skipped, flagged
