from pathlib import Path

from run_watchers import build_watchers


def test_build_watchers_returns_all_three(tmp_path: Path):
    for d in ("Inbox", "Needs_Action", "Accounting"):
        (tmp_path / d).mkdir()
    (tmp_path / "Accounting" / "Current_Month.md").write_text("|h|\n|-|\n")
    ws = build_watchers(tmp_path, tmp_path / "state")
    names = {type(w).__name__ for w in ws}
    assert names == {"InboxWatcher", "FinanceWatcher", "GmailWatcher"}
