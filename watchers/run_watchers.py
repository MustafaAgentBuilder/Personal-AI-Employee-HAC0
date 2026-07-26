"""Entry point: uv run python run_watchers.py [--once] [--interval N]"""
import argparse
import time
from pathlib import Path

from ai_watchers.base import BaseWatcher
from ai_watchers.finance_watcher import FinanceWatcher
from ai_watchers.gmail_watcher import GmailWatcher
from ai_watchers.inbox_watcher import InboxWatcher
from ai_watchers.schema import find_repo_root, vault_path


def build_watchers(vault: Path, state_dir: Path) -> list[BaseWatcher]:
    return [
        InboxWatcher(vault, state_dir),
        FinanceWatcher(vault, state_dir),
        GmailWatcher(vault, state_dir),
    ]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="single pass then exit")
    ap.add_argument("--interval", type=int, default=30)
    args = ap.parse_args()

    state_dir = find_repo_root() / "watchers" / "state"
    watchers = build_watchers(vault_path(), state_dir)
    while True:
        for w in watchers:
            try:
                for f in w.check_once():
                    print(f"[{type(w).__name__}] created {f.name}")
            except Exception as exc:  # noqa: BLE001 — one sick watcher must not kill the others
                print(f"[{type(w).__name__}] ERROR: {exc}")
        if args.once:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
