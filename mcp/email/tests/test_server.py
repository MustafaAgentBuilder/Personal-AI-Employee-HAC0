"""Registration-only checks: the server is a thin wrapper, actions.py holds the logic.

Uses the sync `_tool_manager` rather than the async `mcp.list_tools()` so the suite
needs no async plugin (pytest-asyncio is not an approved dependency).
"""
from pathlib import Path

from email_mcp import server


def _tools() -> dict:
    return {t.name: t for t in server.mcp._tool_manager.list_tools()}


def test_exactly_the_contracted_tools_are_registered():
    # mcp-tools.md names these two. An extra tool here is a door S4 never audited.
    assert set(_tools()) == {"send_email", "list_recent"}


def test_send_email_docstring_warns_about_dry_run():
    # Claude reads this description as guidance before calling it.
    description = _tools()["send_email"].description
    assert "DRY_RUN" in description
    assert "approval" in description.lower()


def test_server_delegates_rather_than_reimplements():
    # If the server ever grows its own send path, DRY_RUN/rate-limit/audit could be
    # bypassed by choosing this door instead of the CLI.
    text = Path(server.__file__).read_text(encoding="utf-8")
    assert "actions.send_email" in text
    assert "_gmail_send" not in text
