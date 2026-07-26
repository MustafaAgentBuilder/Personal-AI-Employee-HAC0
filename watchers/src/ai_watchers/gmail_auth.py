"""One-time OAuth bootstrap: uv run python -m ai_watchers.gmail_auth"""
from dotenv import load_dotenv
from google_auth_oauthlib.flow import InstalledAppFlow

from .gmail_watcher import SCOPES
from .schema import find_repo_root, repo_relative

load_dotenv(find_repo_root() / ".env")   # env-vars.md v2


def main() -> None:
    client = repo_relative("GMAIL_CREDENTIALS_PATH",
                           "secrets/gmail_oauth_client.json")
    token = repo_relative("GMAIL_TOKEN_PATH", "secrets/gmail_token.json")
    if not client.exists():
        raise SystemExit(f"Missing {client} — follow docs/credentials-setup.md")
    flow = InstalledAppFlow.from_client_secrets_file(str(client), SCOPES)
    creds = flow.run_local_server(port=0)
    token.parent.mkdir(parents=True, exist_ok=True)
    token.write_text(creds.to_json(), encoding="utf-8")
    print(f"Token saved to {token}. Gmail watcher will activate on next run.")


if __name__ == "__main__":
    main()
