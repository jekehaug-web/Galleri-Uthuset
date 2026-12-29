#!/usr/bin/env python3
"""Kjør lokal OAuth for Hannes Google Disk og lagre token under .streamlit/.

Forutsetter at [galleri.oauth] client_id/client_secret ligger i .streamlit/secrets.toml
(eller at du sender dem som miljøvariabler GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET).

Bruk:
  python scripts/drive_oauth_connect.py
"""

from __future__ import annotations

import os
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from google_auth_oauthlib.flow import InstalledAppFlow  # noqa: E402
from googleapiclient.discovery import build  # noqa: E402

import drive_auth as da  # noqa: E402

SECRETS = da.STREAMLIT_DIR / "secrets.toml"


def load_client() -> dict[str, str]:
    client_id = os.environ.get("GOOGLE_CLIENT_ID")
    client_secret = os.environ.get("GOOGLE_CLIENT_SECRET")
    if SECRETS.exists():
        with SECRETS.open("rb") as fh:
            data = tomllib.load(fh)
        oauth = (data.get("galleri") or {}).get("oauth") or data.get("oauth") or {}
        auth = data.get("auth") or {}
        named = auth.get("google") or {}
        client_id = (
            client_id
            or oauth.get("client_id")
            or auth.get("client_id")
            or named.get("client_id")
        )
        client_secret = (
            client_secret
            or oauth.get("client_secret")
            or auth.get("client_secret")
            or named.get("client_secret")
        )
    if not client_id or not client_secret:
        print(
            "Mangler client_id/client_secret. Fyll [galleri.oauth] "
            "eller [auth] i .streamlit/secrets.toml"
        )
        sys.exit(1)
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
    }


def main() -> None:
    client = load_client()
    flow = InstalledAppFlow.from_client_config(
        {
            "installed": {
                "client_id": client["client_id"],
                "client_secret": client["client_secret"],
                "auth_uri": client["auth_uri"],
                "token_uri": client["token_uri"],
                "redirect_uris": ["http://localhost"],
            }
        },
        scopes=da.DRIVE_SCOPES,
    )
    print("Åpner nettleser for Google-innlogging…")
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    token_data = da.credentials_to_token_dict(creds, client)
    path = da.save_token_dict(token_data)
    print(f"Lagret token: {path}")

    service = build("drive", "v3", credentials=creds)
    email = da.get_user_email(service)
    da.save_local_config({"drive_mode": "oauth", "connected_email": email or ""})
    if email:
        print(f"Innlogget som: {email}")
    print("Åpne appen og fullfør mappevalg i veiviseren (fane Backup / Disk).")
    if token_data.get("refresh_token"):
        print("\nFor Streamlit Cloud, legg til under [galleri.oauth]:")
        print(f'refresh_token = "{token_data["refresh_token"]}"')


if __name__ == "__main__":
    main()
