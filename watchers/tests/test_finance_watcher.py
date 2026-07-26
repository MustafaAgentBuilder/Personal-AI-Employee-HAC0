from pathlib import Path

from ai_watchers.finance_watcher import FinanceWatcher

LEDGER_HEADER = (
    "# Ledger\n\n"
    "| Date | Description | Amount | Category | Flag |\n"
    "|---|---|---|---|---|\n"
)


def make_vault(tmp_path: Path) -> Path:
    for d in ("Inbox", "Needs_Action", "Accounting"):
        (tmp_path / d).mkdir()
    (tmp_path / "Accounting" / "Current_Month.md").write_text(LEDGER_HEADER)
    return tmp_path


def write_csv(vault: Path) -> Path:
    csv_file = vault / "Inbox" / "bank_july.csv"
    csv_file.write_text(
        "Date,Description,Amount\n"
        "2026-07-20,Client payment - Project Alpha,450.00\n"
        "2026-07-21,Spotify subscription,-9.99\n"
        "2026-07-22,New laptop,-899.00\n"
    )
    return csv_file


def test_rows_appended_and_big_amount_flagged(tmp_path: Path):
    vault = make_vault(tmp_path)
    write_csv(vault)
    w = FinanceWatcher(vault, tmp_path / "state", flag_threshold=100.0)

    created = w.check_once()

    ledger = (vault / "Accounting" / "Current_Month.md").read_text(encoding="utf-8")
    assert "Client payment - Project Alpha" in ledger
    assert ledger.count("| ⚠️ |") == 2   # 450.00 and -899.00 exceed 100
    assert len(created) == 1                      # one summary action item
    item = created[0].read_text(encoding="utf-8")
    assert "type: finance" in item
    assert "3 new transactions" in item and "2 flagged" in item


def test_rows_land_inside_table_not_below_trailing_prose(tmp_path: Path):
    """The real Accounting/Current_Month.md has explanatory text below the
    table. Rows appended after it would not render as table rows."""
    vault = make_vault(tmp_path)
    ledger = vault / "Accounting" / "Current_Month.md"
    ledger.write_text(LEDGER_HEADER + "\n*Empty — rows appear here.*\n")
    write_csv(vault)

    FinanceWatcher(vault, tmp_path / "state", flag_threshold=100.0).check_once()

    lines = ledger.read_text(encoding="utf-8").splitlines()
    prose = next(i for i, ln in enumerate(lines) if ln.startswith("*Empty"))
    rows = [i for i, ln in enumerate(lines) if ln.startswith("| 2026-07-")]
    assert rows, "no transaction rows written"
    assert max(rows) < prose, "rows must sit inside the table, above the prose"


def test_csv_not_reprocessed(tmp_path: Path):
    vault = make_vault(tmp_path)
    write_csv(vault)
    w = FinanceWatcher(vault, tmp_path / "state", flag_threshold=100.0)
    w.check_once()
    assert w.check_once() == []


def test_malformed_csv_quarantined_not_crashed(tmp_path: Path):
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "junk.csv").write_text("this,is,not\nthe,right,shape")
    w = FinanceWatcher(vault, tmp_path / "state", flag_threshold=100.0)

    created = w.check_once()                      # must not raise

    assert len(created) == 1
    assert "priority: high" in created[0].read_text(encoding="utf-8")
