"""Google OAuth credentials helper for Gmail and Calendar."""

from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar",
]


def get_credentials(credentials_path: str, token_path: str):
    """
    Load or obtain Google OAuth credentials. Runs local server for first-time auth.
    Returns Credentials. Raises on missing credentials_file or auth failure.
    """
    creds_path = Path(credentials_path).expanduser().resolve()
    token_path_expanded = Path(token_path).expanduser().resolve()
    if not creds_path.exists():
        raise FileNotFoundError(f"Google credentials file not found: {creds_path}")
    creds = None
    if token_path_expanded.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(token_path_expanded), SCOPES)
        except Exception:
            pass
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(creds_path), SCOPES)
            creds = flow.run_local_server(port=0)
        token_path_expanded.parent.mkdir(parents=True, exist_ok=True)
        token_path_expanded.write_text(creds.to_json(), encoding="utf-8")
    return creds
