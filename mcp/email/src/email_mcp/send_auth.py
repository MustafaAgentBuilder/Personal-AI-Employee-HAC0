"""One-time OAuth for the SEND scope.

Deliberately a separate token file from the watcher's read-only token: at Platinum
the cloud agent gets read access while send stays local-only, so a compromised VM
can read mail but can never speak as Mustafa.

Run: uv run python -m email_mcp.send_auth
"""
from google_auth_oauthlib.flow import InstalledAppFlow
from vaultio.core import secret_path

from .actions import SEND_SCOPES


def main() -> None:
    client = secret_path("GMAIL_CREDENTIALS_PATH", "secrets/gmail_oauth_client.json")
    token = secret_path("GMAIL_SEND_TOKEN_PATH", "secrets/gmail_send_token.json")
    if not client.exists():
        raise SystemExit(f"Missing {client} — see docs/credentials-setup.md")
    creds = InstalledAppFlow.from_client_secrets_file(
        str(client), SEND_SCOPES).run_local_server(port=0)
    token.parent.mkdir(parents=True, exist_ok=True)
    token.write_text(creds.to_json(), encoding="utf-8")
    print(f"Send token saved to {token}")


if __name__ == "__main__":
    main()
