"""Email actions — the ONLY place in this system where a send can happen.

Both front doors (server.py for Claude, cli.py for the orchestrator) are thin
wrappers over this module, so DRY_RUN, the hourly rate limit and the audit line
cannot be bypassed by picking a different door.

Contracts: specs/contracts/mcp-tools.md, vault-folders.md (schema D), env-vars.md.
"""
import base64
import mimetypes
import re
from email.message import EmailMessage
from pathlib import Path

from vaultio.core import audit, count_recent_actions, env, repo_root, secret_path

SEND_SCOPES = ["https://www.googleapis.com/auth/gmail.send"]
READ_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

# Deliberately loose: this rejects typos and mis-parsed warrants ("not-an-email",
# a whole markdown line), not exotic-but-legal addresses. Gmail is the real
# validator; our job is to refuse the obviously-wrong before touching the network.
_ADDRESS = re.compile(r"^[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+$")

_DEFAULT_SIGNATURE = "Mustafa\n— sent with help from my AI assistant"


class RateLimitExceeded(Exception):
    """Raised only by callers that want the hard stop; send_email refuses instead."""


def _signature() -> str:
    """Read the signature from Company_Handbook.md — the human-facing knob.

    Hardcoding it would repeat D10 (a config file read by nothing): Mustafa edits
    the Handbook, nothing changes, and the vault-as-config promise quietly breaks.
    """
    handbook = _resolve(env("VAULT_PATH", "AI_Employee_Vault")) / "Company_Handbook.md"
    try:
        text = handbook.read_text(encoding="utf-8")
    except OSError:
        return _DEFAULT_SIGNATURE
    blocks = re.findall(r"```\s*\n(.*?)```", text, re.DOTALL)
    return blocks[0].strip() if blocks else _DEFAULT_SIGNATURE


def _resolve(path_str: str) -> Path:
    p = Path(path_str)
    return p if p.is_absolute() else repo_root() / p


def _credentials(token_env: str, default: str, scopes: list[str]):
    from google.oauth2.credentials import Credentials
    token = secret_path(token_env, default)
    if not token.exists():
        raise RuntimeError(
            f"missing token {token} — run the one-time consent for {token_env}")
    return Credentials.from_authorized_user_file(str(token), scopes)


def _gmail_send(raw: str) -> dict:
    """The ONLY function in this package that touches the network on a send.

    Keeping this seam is what lets every test above run with no credentials and
    no network — and what proves DRY_RUN never reaches Gmail.
    """
    from googleapiclient.discovery import build
    creds = _credentials("GMAIL_SEND_TOKEN_PATH", "secrets/gmail_send_token.json",
                         SEND_SCOPES)
    service = build("gmail", "v1", credentials=creds, cache_discovery=False)
    return service.users().messages().send(userId="me", body={"raw": raw}).execute()


def _gmail_list(query: str, max_results: int) -> list[dict]:
    """Read-only counterpart of _gmail_send, on the WATCHER's read token."""
    from googleapiclient.discovery import build
    creds = _credentials("GMAIL_TOKEN_PATH", "secrets/gmail_token.json", READ_SCOPES)
    service = build("gmail", "v1", credentials=creds, cache_discovery=False)
    listing = service.users().messages().list(
        userId="me", q=query, maxResults=max_results).execute()
    out = []
    for ref in listing.get("messages", []):
        msg = service.users().messages().get(
            userId="me", id=ref["id"], format="metadata",
            metadataHeaders=["From", "Subject"]).execute()
        headers = {h["name"]: h["value"]
                   for h in msg.get("payload", {}).get("headers", [])}
        out.append({
            "id": msg.get("id"),
            "from": headers.get("From", ""),
            "subject": headers.get("Subject", ""),
            "snippet": msg.get("snippet", ""),
        })
    return out


def _build_raw(to: str, subject: str, body: str, attachment: Path | None) -> str:
    msg = EmailMessage()
    msg["To"] = to
    msg["Subject"] = subject
    signature = _signature()
    text = body.rstrip()
    if not text.endswith(signature):
        text = f"{text}\n\n{signature}\n"
    msg.set_content(text)
    if attachment is not None:
        guess, _ = mimetypes.guess_type(attachment.name)
        maintype, _, subtype = (guess or "application/octet-stream").partition("/")
        msg.add_attachment(attachment.read_bytes(), maintype=maintype,
                           subtype=subtype, filename=attachment.name)
    return base64.urlsafe_b64encode(msg.as_bytes()).decode()


def _refuse(to: str, params: dict, reason: str) -> dict:
    """A refusal is logged result=failure: a rate-limit stop recorded as 'success'
    would make the limit invisible in the very trail that exists to prove it."""
    audit("email_send", to, params, dry_run=_dry_run(), result="failure",
          error=reason, actor="email-mcp")
    return {"status": "refused", "message_id": None, "dry_run": _dry_run(),
            "reason": reason}


def _dry_run() -> bool:
    return env("DRY_RUN", "true").lower() != "false"


def send_email(to: str, subject: str, body: str,
               attachment_path: str | None = None, *,
               approval_status: str = "n/a", approved_by: str = "n/a") -> dict:
    """Send one email. Honors DRY_RUN and the hourly rate limit; always audited.

    `approval_status`/`approved_by` are passed by cli.py when executing a warrant a
    human approved, so the audit line records WHO authorised the send rather than a
    blanket "n/a" — that trail is the evidence HITL actually happened.
    """
    params = {"subject": subject}
    if attachment_path:
        params["attachment"] = attachment_path

    # 1. Validate before anything else, so a bad warrant is refused in DRY_RUN too.
    if not _ADDRESS.match((to or "").strip()):
        return _refuse(to, params, f"invalid recipient address: {to!r}")

    attachment: Path | None = None
    if attachment_path:
        attachment = _resolve(attachment_path)
        if not attachment.is_file():
            return _refuse(to, params,
                           f"attachment not found: {attachment}")

    # 2. Rate limit, counted from the audit log so a restart cannot reset the quota.
    limit = int(env("MAX_EMAILS_PER_HOUR", "10"))
    if count_recent_actions("email_send", 3600) >= limit:
        return _refuse(to, params,
                       f"rate limit reached: {limit} emails/hour already sent")

    # 3. DRY_RUN stops here — validated, audited, network untouched.
    if _dry_run():
        audit("email_send", to, params, approval_status=approval_status,
              approved_by=approved_by, dry_run=True, result="success",
              actor="email-mcp")
        return {"status": "dry_run", "message_id": None, "dry_run": True,
                "reason": None,
                "would_have": {"to": to, "subject": subject,
                               "attachment": attachment_path}}

    # 4. Real send. A transport error is logged, then re-raised so the CLI exits != 0.
    raw = _build_raw(to, subject, body, attachment)
    try:
        sent = _gmail_send(raw)
    except Exception as exc:
        audit("email_send", to, params, approval_status=approval_status,
              approved_by=approved_by, dry_run=False, result="failure",
              error=f"{type(exc).__name__}: {exc}", actor="email-mcp")
        raise

    audit("email_send", to, params, approval_status=approval_status,
          approved_by=approved_by, dry_run=False, result="success",
          actor="email-mcp")
    return {"status": "sent", "message_id": sent.get("id"), "dry_run": False,
            "reason": None}


def list_recent(query: str = "is:unread", max_results: int = 10) -> list[dict]:
    """List recent messages (read-only) so Claude can reference real mail.

    Uses the watcher's READ token, never the send token: at Platinum the cloud
    agent holds read access while send stays local-only.
    """
    try:
        messages = _gmail_list(query, max_results)
    except Exception as exc:
        audit("email_list", query, {"max_results": max_results}, dry_run=False,
              result="failure", error=f"{type(exc).__name__}: {exc}",
              actor="email-mcp")
        raise
    audit("email_list", query, {"max_results": max_results, "found": len(messages)},
          dry_run=False, result="success", actor="email-mcp")
    return messages
