"""MCP server exposing email tools to Claude. Thin — all logic is in actions.py.

Note what is NOT here: an `execute_approval` tool. Executing a human-approved
warrant goes through cli.py, so no model sits between the approval and the send.
This door is for drafting and reading only.
"""
from mcp.server.fastmcp import FastMCP

from . import actions

mcp = FastMCP("email")


@mcp.tool()
def send_email(to: str, subject: str, body: str,
               attachment_path: str | None = None) -> dict:
    """Send an email. Honors DRY_RUN and the hourly rate limit; every call is audited.
    For anything sensitive, write an approval file instead of calling this."""
    return actions.send_email(to=to, subject=subject, body=body,
                              attachment_path=attachment_path)


@mcp.tool()
def list_recent(query: str = "is:unread", max_results: int = 10) -> list[dict]:
    """List recent messages (read-only) so Claude can reference real mail."""
    return actions.list_recent(query=query, max_results=max_results)


if __name__ == "__main__":
    mcp.run()
