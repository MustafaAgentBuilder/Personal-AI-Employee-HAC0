"""Repros for the Wave 1 review's data-loss findings (D1, D2, D3, D5, D6, D7, D8).

Each test here failed against the pre-fix code. They encode the durability rules
in specs/contracts/vault-folders.md, not incidental implementation detail.
"""
import json
import re
from pathlib import Path

import pytest

from ai_watchers.base import SeenStore
from ai_watchers.finance_watcher import FinanceWatcher
from ai_watchers.inbox_watcher import InboxWatcher

TXN_TABLE = (
    "| Date | Description | Amount | Category | Flag |\n"
    "|---|---|---|---|---|\n"
)
CSV_BODY = (
    "Date,Description,Amount\n"
    "2026-07-20,Client payment - Project Alpha,450.00\n"
    "2026-07-21,Spotify subscription,-9.99\n"
    "2026-07-22,New laptop,-899.00\n"
)


def make_vault(tmp_path: Path, ledger_body: str = TXN_TABLE) -> Path:
    for d in ("Inbox", "Needs_Action", "Accounting"):
        (tmp_path / d).mkdir()
    (tmp_path / "Accounting" / "Current_Month.md").write_text(
        "# Ledger\n\n" + ledger_body, encoding="utf-8")
    return tmp_path


def ledger_text(vault: Path) -> str:
    return (vault / "Accounting" / "Current_Month.md").read_text(encoding="utf-8")


def txn_rows(vault: Path) -> list[str]:
    return [ln for ln in ledger_text(vault).splitlines()
            if ln.startswith("| 2026-")]


def finance(vault: Path, tmp_path: Path, **kw) -> FinanceWatcher:
    return FinanceWatcher(vault, tmp_path / "state", flag_threshold=100.0, **kw)


# ── D1 🔴 ledger written before the seen-mark → unbounded duplicate rows ──────

def test_failed_apply_never_duplicates_ledger_rows(tmp_path: Path, monkeypatch):
    """Durability rule 2: accounting is at-most-once. If the apply step fails,
    the CSV must stay claimed — re-appending every poll is the corruption."""
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "bank.csv").write_text(CSV_BODY)
    w = finance(vault, tmp_path)

    def boom(*_a, **_kw):
        raise OSError("ledger locked by Obsidian")

    monkeypatch.setattr(FinanceWatcher, "_append_to_table", boom)

    for _ in range(3):          # three poll cycles, as the 30s loop would
        w.check_once()          # must not raise; run() would swallow it anyway

    assert txn_rows(vault) == [], "no rows should be applied when apply failed"


def test_failed_apply_raises_a_high_priority_alert(tmp_path: Path, monkeypatch):
    """A claimed-but-unapplied import must be visible, not silent."""
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "bank.csv").write_text(CSV_BODY)
    w = finance(vault, tmp_path)
    monkeypatch.setattr(FinanceWatcher, "_append_to_table",
                        lambda *_a, **_kw: (_ for _ in ()).throw(OSError("disk full")))

    created = [p for p in w.check_once() if p]

    assert len(created) == 1
    alert = created[0].read_text(encoding="utf-8")
    assert "priority: high" in alert
    assert "re-run" in alert.lower() or "re-import" in alert.lower()


def test_claim_survives_across_watcher_instances(tmp_path: Path, monkeypatch):
    """The claim must be on disk, not in memory — the scheduled task restarts."""
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "bank.csv").write_text(CSV_BODY)
    monkeypatch.setattr(FinanceWatcher, "_append_to_table",
                        lambda *_a, **_kw: (_ for _ in ()).throw(OSError("boom")))
    finance(vault, tmp_path).check_once()

    monkeypatch.undo()
    finance(vault, tmp_path).check_once()   # fresh process, ledger now writable

    assert txn_rows(vault) == [], "a claimed CSV must not silently re-apply later"


# ── D2 🔴 same-stem files silently destroy each other ────────────────────────

def test_same_stem_different_extensions_both_survive(tmp_path: Path):
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "report.pdf").write_bytes(b"%PDF pdf-content")
    (vault / "Inbox" / "report.docx").write_bytes(b"PK docx-content")

    created = InboxWatcher(vault, tmp_path / "state").check_once()

    assert len(created) == 2
    assert len({p.name for p in created}) == 2, "distinct files, distinct items"
    on_disk = list((vault / "Needs_Action").glob("FILE_DROP_*.md"))
    assert len(on_disk) == 2, "second item overwrote the first"
    bodies = "\n".join(p.read_text(encoding="utf-8") for p in on_disk)
    assert "report.pdf" in bodies and "report.docx" in bodies


def test_never_writes_onto_an_existing_action_item(tmp_path: Path):
    """Schema A: 'Never write_text() onto a path that already exists.'"""
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "invoice.pdf").write_bytes(b"new")
    w = InboxWatcher(vault, tmp_path / "state")
    squatter = (vault / "Needs_Action"
                / w._item_name_for("invoice.pdf"))   # same name, pre-existing
    squatter.write_text("PRECIOUS HUMAN NOTES", encoding="utf-8")

    created = w.check_once()

    assert squatter.read_text(encoding="utf-8") == "PRECIOUS HUMAN NOTES"
    assert created[0] != squatter
    assert created[0].name.endswith("_2.md")


# ── D3 🔴 filename-only dedupe: duplicates AND permanent blindness ───────────

def test_renamed_copy_of_same_bytes_is_not_reimported(tmp_path: Path):
    """Browsers produce 'statement (1).csv' for identical data."""
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "statement.csv").write_text(CSV_BODY)
    w = finance(vault, tmp_path)
    w.check_once()
    (vault / "Inbox" / "statement (1).csv").write_text(CSV_BODY)

    w.check_once()

    assert len(txn_rows(vault)) == 3, "same bytes must import exactly once"


def test_reused_filename_with_new_content_is_still_imported(tmp_path: Path):
    """Banks reuse 'statement.csv' monthly — filename keying goes blind."""
    vault = make_vault(tmp_path)
    csv = vault / "Inbox" / "statement.csv"
    csv.write_text(CSV_BODY)
    w = finance(vault, tmp_path)
    w.check_once()

    csv.write_text("Date,Description,Amount\n2026-08-01,August rent,-1200.00\n")
    created = w.check_once()

    assert len(created) == 1, "next month's statement was silently ignored"
    assert any("August rent" in r for r in txn_rows(vault))


def test_ledger_rows_deduped_on_date_description_amount(tmp_path: Path):
    """Overlapping exports must not double a transaction."""
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "week1.csv").write_text(CSV_BODY)
    w = finance(vault, tmp_path)
    w.check_once()
    (vault / "Inbox" / "week2.csv").write_text(       # overlaps by one txn
        "Date,Description,Amount\n"
        "2026-07-22,New laptop,-899.00\n"
        "2026-07-25,Domain renewal,-14.00\n"
    )

    w.check_once()

    assert len([r for r in txn_rows(vault) if "New laptop" in r]) == 1
    assert any("Domain renewal" in r for r in txn_rows(vault))


def test_human_edited_category_survives_reimport(tmp_path: Path):
    """Single-writer rule: the human owns Category; never rewrite existing rows."""
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "a.csv").write_text(CSV_BODY)
    w = finance(vault, tmp_path)
    w.check_once()
    led = vault / "Accounting" / "Current_Month.md"
    led.write_text(ledger_text(vault).replace(
        "| New laptop | -899.00 |  |", "| New laptop | -899.00 | Equipment |"),
        encoding="utf-8")
    (vault / "Inbox" / "b.csv").write_text(CSV_BODY.replace("bank", "x"))

    w.check_once()

    assert "| Equipment |" in ledger_text(vault), "human annotation was clobbered"


# ── D5 🟠 raw CSV text injected into the markdown table ─────────────────────

def test_pipes_in_description_are_escaped(tmp_path: Path):
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "bank.csv").write_text(
        "Date,Description,Amount\n2026-07-20,ACH | REF 99 | MEMO,450.00\n")

    finance(vault, tmp_path).check_once()

    row = txn_rows(vault)[0]
    assert r"ACH \| REF 99 \| MEMO" in row, "pipes reached the table raw"
    # Split on UNESCAPED pipes only — that is what a markdown renderer does.
    cells = re.split(r"(?<!\\)\|", row.strip().strip("|"))
    assert len(cells) == 5, f"row must stay 5 columns, got {len(cells)}: {row}"
    assert cells[2].strip() == "450.00", "amount shifted out of its column"


def test_embedded_newline_does_not_terminate_the_table(tmp_path: Path):
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "bank.csv").write_text(
        'Date,Description,Amount\n2026-07-20,"Line one\nLine two",450.00\n')

    finance(vault, tmp_path).check_once()

    rows = txn_rows(vault)
    assert len(rows) == 1
    assert "Line one Line two" in rows[0]
    assert "\n" not in rows[0]


# ── D6 🟠 a torn state file kills the process at startup, permanently ────────

def test_torn_state_file_is_quarantined_not_fatal(tmp_path: Path):
    state = tmp_path / "state" / "finance_seen.json"
    state.parent.mkdir(parents=True)
    state.write_text('["abc", "de')            # killed mid-write

    store = SeenStore(state)                   # must not raise

    assert store.is_seen("abc") is False       # starts empty, not crashed
    assert store.corrupt_backup is not None
    assert store.corrupt_backup.exists(), "torn file must be kept for forensics"


def test_zero_byte_state_file_is_corrupt_not_empty(tmp_path: Path):
    """A truncated write looks identical to 'nothing seen yet' — and silently
    re-imports every CSV. It must be treated as corruption."""
    state = tmp_path / "state" / "finance_seen.json"
    state.parent.mkdir(parents=True)
    state.write_text("")

    store = SeenStore(state)

    assert store.corrupt_backup is not None, "zero bytes was treated as 'empty'"


def test_corrupt_state_raises_a_high_priority_item(tmp_path: Path):
    vault = make_vault(tmp_path)
    state = tmp_path / "state" / "finance_seen.json"
    state.parent.mkdir(parents=True)
    state.write_text("{ not json")

    finance(vault, tmp_path)                   # construction emits the alert

    # `system` per vault-folders.md (S0 ruling); was `manual` in Wave 1.
    alerts = list((vault / "Needs_Action").glob("SYSTEM_*.md"))
    assert len(alerts) == 1
    assert "priority: high" in alerts[0].read_text(encoding="utf-8")


def test_mark_is_atomic_and_leaves_no_temp_file(tmp_path: Path):
    state = tmp_path / "state" / "seen.json"
    store = SeenStore(state)
    store.mark("a")
    store.mark("b")

    assert json.loads(state.read_text(encoding="utf-8")) == ["a", "b"]
    assert list(state.parent.glob("*.tmp")) == []


# ── D7 🟠 a blank env var resolves to the repo root and passes .exists() ─────

def test_blank_token_path_leaves_gmail_dormant(tmp_path: Path, monkeypatch):
    from ai_watchers.gmail_watcher import GmailWatcher
    monkeypatch.setenv("GMAIL_TOKEN_PATH", "")     # .env ships blank vars
    (tmp_path / "Needs_Action").mkdir()

    w = GmailWatcher(tmp_path, tmp_path / "state")

    assert w.enabled is False, "blank env resolved to the repo root and 'enabled'"
    assert w.check_once() == []


def test_blank_vault_path_falls_back_to_default(monkeypatch):
    from ai_watchers.schema import vault_path
    monkeypatch.setenv("VAULT_PATH", "")

    assert vault_path().name == "AI_Employee_Vault"


# ── D8 🟡 table anchor is "last pipe line in the file" ───────────────────────

def test_rows_land_in_the_transactions_table_not_a_later_one(tmp_path: Path):
    vault = make_vault(tmp_path, TXN_TABLE + "\n## Monthly summary\n\n"
                       "| Month | Total |\n|---|---|\n| July | 0.00 |\n")
    (vault / "Inbox" / "bank.csv").write_text(CSV_BODY)

    finance(vault, tmp_path).check_once()

    lines = ledger_text(vault).splitlines()
    summary = next(i for i, ln in enumerate(lines) if ln.startswith("## Monthly"))
    rows = [i for i, ln in enumerate(lines) if ln.startswith("| 2026-")]
    assert rows and max(rows) < summary, "rows leaked into the summary table"


def test_rows_stay_above_trailing_prose(tmp_path: Path):
    vault = make_vault(tmp_path, TXN_TABLE + "\n*Empty — rows appear here.*\n")
    (vault / "Inbox" / "bank.csv").write_text(CSV_BODY)

    finance(vault, tmp_path).check_once()

    lines = ledger_text(vault).splitlines()
    prose = next(i for i, ln in enumerate(lines) if ln.startswith("*Empty"))
    assert max(i for i, ln in enumerate(lines) if ln.startswith("| 2026-")) < prose


def test_ledger_with_no_table_gets_one(tmp_path: Path):
    vault = make_vault(tmp_path, "*No table here yet.*\n")
    (vault / "Inbox" / "bank.csv").write_text(CSV_BODY)

    finance(vault, tmp_path).check_once()

    text = ledger_text(vault)
    assert "| Date | Description | Amount | Category | Flag |" in text
    assert len(txn_rows(vault)) == 3


# ── D10 🟠 .env is read by nothing ───────────────────────────────────────────

def test_flag_threshold_is_read_from_the_environment(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("FLAG_THRESHOLD_USD", "500")
    vault = make_vault(tmp_path)
    (vault / "Inbox" / "bank.csv").write_text(CSV_BODY)

    FinanceWatcher(vault, tmp_path / "state").check_once()

    # At $500: 450.00 and -9.99 are under, only -899.00 trips.
    flagged = [r for r in txn_rows(vault) if "⚠️" in r]
    assert len(flagged) == 1, "env threshold ignored; still flagging at $100"
    assert "New laptop" in flagged[0]


def test_blank_threshold_falls_back_to_default(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("FLAG_THRESHOLD_USD", "")

    w = FinanceWatcher(make_vault(tmp_path), tmp_path / "state")

    assert w.flag_threshold == 100.0


def test_entry_point_loads_dotenv():
    """env-vars.md v2: every entry point loads the repo-root .env."""
    import run_watchers
    assert hasattr(run_watchers, "load_dotenv")
    src = Path(run_watchers.__file__).read_text(encoding="utf-8")
    assert 'load_dotenv(find_repo_root() / ".env")' in src


def test_runner_survives_a_watcher_that_cannot_be_built(tmp_path, monkeypatch, capsys):
    """D6: build_watchers() ran outside the try — a raise killed the task."""
    import run_watchers
    monkeypatch.setattr(run_watchers, "build_watchers",
                        lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("torn state")))
    monkeypatch.setattr("sys.argv", ["run_watchers.py", "--once"])

    run_watchers.main()                        # must not raise

    assert "ERROR" in capsys.readouterr().out


@pytest.mark.parametrize("raw,expected", [
    ("plain", "plain"),
    ("a | b", r"a \| b"),
    ("multi\nline", "multi line"),
    ("  pad  ", "pad"),
])
def test_escape_cell(raw, expected):
    from ai_watchers.schema import escape_cell
    assert escape_cell(raw) == expected
