"""The door the ORCHESTRATOR uses: execute one approval file, no model in the path.

The approval file IS the warrant — a human moved it into Approved/ and that move is
the authorisation. Replaying it through an LLM would put a reasoning step between
"human approved X" and "X happens", the one seam in this system where a model must
not improvise. So this parses schema C and calls the function. Nothing else.

    python -m email_mcp.cli execute --approval-file <path>

Exit codes (S4's approval_executor codes against these):
    0  executed — sent, or dry_run
    1  failed   — transport error; the warrant was good, the send did not land
    2  refused  — the warrant was rejected; re-running it will not help
"""
import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from vaultio.core import audit

from . import actions

ACTION = "send_email"
REQUIRED = ("to", "subject")

EXIT_OK, EXIT_FAILED, EXIT_REFUSED = 0, 1, 2


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Minimal schema-C reader: `key: value` lines between the first two `---`.

    Deliberately not a YAML parser — schema C is a flat string map, and pulling in
    a YAML engine to read it would mean a full parser (anchors, tags, type coercion)
    deciding what a *warrant* says. Fewer moving parts on the authorisation path.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    fields: dict[str, str] = {}
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return fields, "\n".join(lines[i + 1:]).strip()
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        key, sep, value = stripped.partition(":")
        if sep:
            fields[key.strip()] = value.strip().strip("'\"")
    return {}, text          # unterminated frontmatter: treat as no warrant


def _refused(reason: str, target: str) -> tuple[int, dict]:
    """`approval_status="invalid"`, not "approved": the human moved *a* file into
    Approved/, but it did not validate as a mandate for THIS action. Logging it as
    approved would put a line in the trail claiming authorisation that never
    covered the send — the one record that has to stay literally true."""
    audit("email_send", target, {"stage": "warrant_validation"},
          approval_status="invalid", approved_by="human", dry_run=True,
          result="failure", error=reason, actor="email-cli")
    return EXIT_REFUSED, {"status": "refused", "message_id": None,
                          "dry_run": True, "reason": reason}


def execute(approval_file: Path) -> tuple[int, dict]:
    """Re-validate the warrant, then act. Never trusts the caller's word for it."""
    try:
        text = approval_file.read_text(encoding="utf-8")
    except OSError as exc:
        return _refused(f"cannot read approval file: {exc}", str(approval_file))

    fields, body = parse_frontmatter(text)
    target = fields.get("to", approval_file.name)

    if fields.get("type") != "approval_request":
        return _refused(
            f"not an approval request: type={fields.get('type')!r}", target)

    if fields.get("action") != ACTION:
        return _refused(
            f"action {fields.get('action')!r} is not {ACTION!r} — wrong executor",
            target)

    missing = [k for k in REQUIRED if not fields.get(k)]
    if missing:
        return _refused(f"warrant missing required field(s): {', '.join(missing)}",
                        target)

    expires = fields.get("expires")
    if not expires:
        return _refused("warrant has no `expires` — refusing an open-ended mandate",
                        target)
    try:
        deadline = datetime.fromisoformat(expires)
    except ValueError:
        return _refused(f"unparseable `expires`: {expires!r}", target)
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=UTC)
    if deadline <= datetime.now(UTC):
        return _refused(f"warrant expired at {expires} — approval is stale", target)

    # `to` is taken ONLY from frontmatter, never inferred from the body: the human
    # approved the address they read in the frontmatter (mcp-tools.md, defence in depth).
    try:
        result = actions.send_email(
            to=fields["to"], subject=fields["subject"], body=body,
            attachment_path=fields.get("attachment_path") or None,
            approval_status="approved", approved_by="human",
        )
    except Exception as exc:   # noqa: BLE001 — process boundary: every failure must
        # become an exit code and a JSON line, never a traceback S4 has to parse.
        return EXIT_FAILED, {"status": "failed", "message_id": None,
                             "dry_run": False,
                             "reason": f"{type(exc).__name__}: {exc}"}

    code = EXIT_REFUSED if result["status"] == "refused" else EXIT_OK
    return code, result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="email-mcp")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("execute", help="execute one approved warrant")
    run.add_argument("--approval-file", required=True, type=Path)
    args = parser.parse_args(argv)

    code, result = execute(args.approval_file)
    print(json.dumps(result))
    return code


if __name__ == "__main__":
    sys.exit(main())
