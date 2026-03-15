import os
import json
from flask import session, redirect, url_for, request
from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

CLIENT_SECRETS_FILE = "client_secret.json"
SCOPES = ["https://www.googleapis.com/auth/photoslibrary.readonly"]
REDIRECT_URI = "http://localhost:5000/auth/callback"

# Allow HTTP for local development
os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")


def _make_flow():
    return Flow.from_client_secrets_file(
        CLIENT_SECRETS_FILE,
        scopes=SCOPES,
        redirect_uri=REDIRECT_URI,
    )


def login():
    if not os.path.exists(CLIENT_SECRETS_FILE):
        return (
            "client_secret.json not found. Please follow the README setup instructions.",
            500,
        )
    flow = _make_flow()
    auth_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    session["oauth_state"] = state
    return redirect(auth_url)


def callback():
    state = session.get("oauth_state")
    flow = _make_flow()
    flow.fetch_token(authorization_response=request.url, state=state)
    creds = flow.credentials
    session["credentials"] = _creds_to_dict(creds)
    return redirect(url_for("index"))


def logout():
    session.pop("credentials", None)
    session.pop("oauth_state", None)
    return redirect(url_for("index"))


def get_credentials():
    creds_data = session.get("credentials")
    if not creds_data:
        return None
    creds = Credentials(
        token=creds_data["token"],
        refresh_token=creds_data.get("refresh_token"),
        token_uri=creds_data["token_uri"],
        client_id=creds_data["client_id"],
        client_secret=creds_data["client_secret"],
        scopes=creds_data["scopes"],
    )
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        session["credentials"] = _creds_to_dict(creds)
    return creds


def is_authenticated():
    return get_credentials() is not None


def _creds_to_dict(creds):
    return {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": list(creds.scopes) if creds.scopes else SCOPES,
    }
