from pathlib import Path

from .base import BaseWatcher, SeenStore
from .schema import action_filename, needs_action_markdown, repo_relative

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
QUERY = "is:unread newer_than:2d"


def email_to_body(*, from_: str, subject: str, snippet: str) -> str:
    return (
        f"## Email\n\n- From: {from_}\n- Subject: {subject}\n\n"
        f"> {snippet}\n\n"
        f"## Suggested Actions\n"
        f"- [ ] Decide: reply / archive / escalate\n"
    )


class GmailWatcher(BaseWatcher):
    """Polls Gmail for unread mail. Dormant (enabled=False) until token exists."""

    def __init__(self, vault: Path, state_dir: Path):
        super().__init__(vault, state_dir)
        self.token_path = repo_relative("GMAIL_TOKEN_PATH",
                                        "secrets/gmail_token.json")
        self.seen = SeenStore(self.state_dir / "gmail_seen.json")
        self.enabled = self.token_path.exists()
        self._service = None
        if not self.enabled:
            self.log.info("no token at %s — Gmail watcher dormant "
                          "(run gmail_auth after credentials-setup guide)",
                          self.token_path)

    def _svc(self):
        if self._service is None:
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build
            creds = Credentials.from_authorized_user_file(
                str(self.token_path), SCOPES)
            self._service = build("gmail", "v1", credentials=creds,
                                  cache_discovery=False)
        return self._service

    def check_once(self) -> list[Path]:
        if not self.enabled:
            return []
        created: list[Path] = []
        resp = self._svc().users().messages().list(
            userId="me", q=QUERY, maxResults=10).execute()
        for m in resp.get("messages", []):
            if self.seen.is_seen(m["id"]):
                continue
            full = self._svc().users().messages().get(
                userId="me", id=m["id"], format="metadata",
                metadataHeaders=["From", "Subject"]).execute()
            headers = {h["name"]: h["value"]
                       for h in full["payload"]["headers"]}
            body = email_to_body(from_=headers.get("From", "?"),
                                 subject=headers.get("Subject", "(no subject)"),
                                 snippet=full.get("snippet", ""))
            md = needs_action_markdown(item_type="email",
                                       source="gmail_watcher", body=body,
                                       extra={"gmail_id": m["id"]})
            out = self.needs_action / action_filename("email", m["id"])
            out.write_text(md, encoding="utf-8")
            self.seen.mark(m["id"])
            created.append(out)
        return created
