from pathlib import Path

from .base import BaseWatcher
from .schema import repo_relative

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
    """Polls Gmail for unread mail. Dormant until a token exists — and it
    notices the token appearing without needing a restart."""

    SOURCE = "gmail_watcher"
    PAGE_SIZE = 100          # Gmail's per-page maximum
    MAX_PER_POLL = 200       # bound one poll; the rest arrive next cycle

    def __init__(self, vault: Path, state_dir: Path, service=None):
        super().__init__(vault, state_dir)
        self.token_path = repo_relative("GMAIL_TOKEN_PATH",
                                        "secrets/gmail_token.json")
        self.seen = self.make_seen("gmail_seen.json")
        self._service = service
        self._logged_dormant = False

    @property
    def enabled(self) -> bool:
        """Checked per poll, not once at construction: running `gmail_auth`
        while the loop is live used to change nothing until a restart."""
        if self._service is not None:
            return True
        # is_file(), not exists(): a blank env var resolves to the repo root —
        # a directory — and would "activate" the watcher onto a folder.
        if self.token_path.is_file():
            return True
        if not self._logged_dormant:
            self.log.info("no token at %s — Gmail watcher dormant "
                          "(run gmail_auth after credentials-setup guide)",
                          self.token_path)
            self._logged_dormant = True
        return False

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
        page_token = None
        while True:
            resp = self._svc().users().messages().list(
                userId="me", q=QUERY, maxResults=self.PAGE_SIZE,
                pageToken=page_token).execute()
            for m in resp.get("messages", []):
                if len(created) >= self.MAX_PER_POLL:
                    self.log.warning(
                        "hit the %s-message cap this poll; the remaining unread "
                        "mail will be picked up next cycle", self.MAX_PER_POLL)
                    return created
                if self.seen.is_seen(m["id"]):
                    continue
                created.append(self._ingest(m["id"]))
            page_token = resp.get("nextPageToken")
            if not page_token:
                return created

    def _ingest(self, msg_id: str) -> Path:
        full = self._svc().users().messages().get(
            userId="me", id=msg_id, format="metadata",
            metadataHeaders=["From", "Subject"]).execute()
        # A message can come back without the headers we asked for; that is not
        # a reason to lose the mail.
        headers = {h["name"]: h["value"]
                   for h in full.get("payload", {}).get("headers", [])}
        body = email_to_body(from_=headers.get("From", "(unknown sender)"),
                             subject=headers.get("Subject", "(no subject)"),
                             snippet=full.get("snippet", ""))
        out = self.write_item(item_type="email", slug=msg_id, body=body,
                              extra={"gmail_id": msg_id})
        # Dedupe is ours alone — we never mark mail read in Mustafa's inbox.
        self.seen.mark(msg_id)
        return out
