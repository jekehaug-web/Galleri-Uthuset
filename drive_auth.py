"""Google Drive-tilkobling for Hannes egen konto (OAuth) med fallback til service account."""

from __future__ import annotations

import datetime as dt
import json
import tomllib
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

ROOT = Path(__file__).resolve().parent
STREAMLIT_DIR = ROOT / ".streamlit"
TOKEN_PATH = STREAMLIT_DIR / "drive_token.json"
LOCAL_CONFIG_PATH = STREAMLIT_DIR / "galleri_local.toml"

# Begrenset nok til arkivbruk, bred nok til å velge eksisterende mappe.
DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive"]

FOLDER_MIME = "application/vnd.google-apps.folder"
DEFAULT_ARCHIVE_NAME = "Bildearkiv – Galleri Uthuset"


def _safe_secrets_get(secrets: Any, *keys: str, default: Any = None) -> Any:
    """Hent nested nøkkel fra st.secrets uten å kaste."""
    cur = secrets
    try:
        for key in keys:
            cur = cur[key]
        return cur
    except Exception:
        return default


def load_local_config() -> dict[str, Any]:
    if not LOCAL_CONFIG_PATH.exists():
        return {}
    try:
        with LOCAL_CONFIG_PATH.open("rb") as fh:
            data = tomllib.load(fh)
        return dict(data.get("galleri", data))
    except Exception:
        return {}


def save_local_config(updates: dict[str, Any]) -> None:
    """Oppdater lokal galleri-config (gitignorert). Overskriver ikke secrets.toml."""
    STREAMLIT_DIR.mkdir(parents=True, exist_ok=True)
    current = load_local_config()
    current.update({k: v for k, v in updates.items() if v is not None})
    lines = ["# Generert av Galleri Uthuset — ikke commit", "", "[galleri]"]
    for key, value in current.items():
        if isinstance(value, bool):
            lines.append(f"{key} = {'true' if value else 'false'}")
        elif isinstance(value, (int, float)):
            lines.append(f"{key} = {value}")
        else:
            escaped = str(value).replace("\\", "\\\\").replace('"', '\\"')
            lines.append(f'{key} = "{escaped}"')
    LOCAL_CONFIG_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def oauth_client_from_secrets(secrets: Any) -> dict[str, str] | None:
    client_id = _safe_secrets_get(secrets, "galleri", "oauth", "client_id")
    client_secret = _safe_secrets_get(secrets, "galleri", "oauth", "client_secret")
    if not client_id or not client_secret:
        # Alternativ flat struktur
        client_id = client_id or _safe_secrets_get(secrets, "oauth", "client_id")
        client_secret = client_secret or _safe_secrets_get(secrets, "oauth", "client_secret")
    if not client_id or not client_secret:
        return None
    return {
        "client_id": str(client_id),
        "client_secret": str(client_secret),
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
    }


def load_token_dict(secrets: Any | None = None) -> dict[str, Any] | None:
    if TOKEN_PATH.exists():
        try:
            return json.loads(TOKEN_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    if secrets is not None:
        refresh = _safe_secrets_get(secrets, "galleri", "oauth", "refresh_token")
        client = oauth_client_from_secrets(secrets)
        if refresh and client:
            return {
                "refresh_token": str(refresh),
                "token_uri": client["token_uri"],
                "client_id": client["client_id"],
                "client_secret": client["client_secret"],
                "scopes": DRIVE_SCOPES,
            }
    return None


def save_token_dict(token_data: dict[str, Any]) -> Path:
    STREAMLIT_DIR.mkdir(parents=True, exist_ok=True)
    TOKEN_PATH.write_text(
        json.dumps(token_data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return TOKEN_PATH


def clear_oauth_connection() -> None:
    if TOKEN_PATH.exists():
        TOKEN_PATH.unlink()
    cfg = load_local_config()
    for key in ("drive_folder_id", "drive_folder_name", "connected_email", "drive_mode", "last_backup"):
        cfg.pop(key, None)
    if cfg:
        save_local_config(cfg)
    elif LOCAL_CONFIG_PATH.exists():
        LOCAL_CONFIG_PATH.unlink()


def credentials_from_token(token_data: dict[str, Any]) -> Credentials:
    creds = Credentials(
        token=token_data.get("token"),
        refresh_token=token_data.get("refresh_token"),
        token_uri=token_data.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=token_data.get("client_id"),
        client_secret=token_data.get("client_secret"),
        scopes=token_data.get("scopes") or DRIVE_SCOPES,
    )
    if not creds.valid:
        if creds.refresh_token:
            creds.refresh(Request())
            # Oppdater lagret access token
            updated = dict(token_data)
            updated["token"] = creds.token
            if creds.expiry:
                updated["expiry"] = creds.expiry.isoformat()
            save_token_dict(updated)
        else:
            raise RuntimeError("OAuth-token mangler refresh_token. Kjør veiviseren på nytt.")
    return creds


def build_oauth_flow(client: dict[str, str], redirect_uri: str) -> Flow:
    client_config = {
        "web": {
            "client_id": client["client_id"],
            "client_secret": client["client_secret"],
            "auth_uri": client["auth_uri"],
            "token_uri": client["token_uri"],
            "redirect_uris": [redirect_uri],
        }
    }
    return Flow.from_client_config(
        client_config,
        scopes=DRIVE_SCOPES,
        redirect_uri=redirect_uri,
    )


def auth_url_for_flow(flow: Flow, state: str | None = None) -> str:
    kwargs: dict[str, Any] = {
        "access_type": "offline",
        "include_granted_scopes": "true",
        "prompt": "consent",
    }
    if state:
        kwargs["state"] = state
    auth_url, _ = flow.authorization_url(**kwargs)
    return auth_url


def exchange_code(flow: Flow, code: str) -> Credentials:
    flow.fetch_token(code=code.strip())
    return flow.credentials


def credentials_to_token_dict(creds: Credentials, client: dict[str, str]) -> dict[str, Any]:
    return {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": client["token_uri"],
        "client_id": client["client_id"],
        "client_secret": client["client_secret"],
        "scopes": list(creds.scopes or DRIVE_SCOPES),
        "expiry": creds.expiry.isoformat() if creds.expiry else None,
    }


def get_user_email(drive_service) -> str | None:
    try:
        about = drive_service.about().get(fields="user(emailAddress,displayName)").execute()
        user = about.get("user") or {}
        return user.get("emailAddress") or user.get("displayName")
    except Exception:
        return None


def list_drive_folders(drive_service, page_size: int = 50) -> list[dict[str, str]]:
    query = f"mimeType='{FOLDER_MIME}' and trashed=false and 'root' in parents"
    result = (
        drive_service.files()
        .list(
            q=query,
            pageSize=page_size,
            fields="files(id,name)",
            orderBy="name",
            spaces="drive",
        )
        .execute()
    )
    return result.get("files", [])


def create_archive_folder(
    drive_service,
    name: str = DEFAULT_ARCHIVE_NAME,
    *,
    parent_id: str | None = None,
    supports_all_drives: bool = True,
) -> dict[str, str]:
    meta: dict[str, Any] = {"name": name, "mimeType": FOLDER_MIME}
    if parent_id:
        meta["parents"] = [parent_id]
    created = (
        drive_service.files()
        .create(
            body=meta,
            fields="id,name",
            supportsAllDrives=supports_all_drives,
        )
        .execute()
    )
    return {"id": created["id"], "name": created["name"]}


def get_folder_meta(
    drive_service,
    folder_id: str,
    *,
    supports_all_drives: bool = True,
) -> dict[str, str] | None:
    try:
        meta = (
            drive_service.files()
            .get(
                fileId=folder_id,
                fields="id,name,mimeType",
                supportsAllDrives=supports_all_drives,
            )
            .execute()
        )
        if meta.get("mimeType") != FOLDER_MIME:
            return None
        return {"id": meta["id"], "name": meta["name"]}
    except Exception:
        return None


def mark_backup_now() -> str:
    stamp = dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")
    save_local_config({"last_backup": stamp})
    return stamp


def resolve_folder_id(secrets: Any) -> str | None:
    local = load_local_config()
    if local.get("drive_folder_id"):
        return str(local["drive_folder_id"])
    folder = _safe_secrets_get(secrets, "galleri", "drive_folder_id")
    return str(folder) if folder else None


def resolve_drive_mode(secrets: Any) -> str:
    """Returnerer 'oauth', 'service_account' eller 'none'."""
    token = load_token_dict(secrets)
    if token and token.get("refresh_token") and oauth_client_from_secrets(secrets):
        return "oauth"
    if token and token.get("refresh_token") and token.get("client_id"):
        return "oauth"
    try:
        _ = secrets["connections"]["gsheets"]
        return "service_account"
    except Exception:
        return "none"


def get_drive_service_oauth(secrets: Any):
    token = load_token_dict(secrets)
    if not token:
        raise RuntimeError("Ingen OAuth-token. Fullfør veiviseren først.")
    # Fyll inn client fra secrets om token-fil mangler dem
    client = oauth_client_from_secrets(secrets)
    if client:
        token.setdefault("client_id", client["client_id"])
        token.setdefault("client_secret", client["client_secret"])
        token.setdefault("token_uri", client["token_uri"])
    creds = credentials_from_token(token)
    return build("drive", "v3", credentials=creds)


def get_drive_service_sa(secrets: Any):
    creds_info = dict(secrets["connections"]["gsheets"])
    # streamlit-gsheets kan ha ekstra felt
    creds = service_account.Credentials.from_service_account_info(
        creds_info,
        scopes=DRIVE_SCOPES,
    )
    return build("drive", "v3", credentials=creds)


def get_drive_service(secrets: Any, prefer: str | None = None):
    """
    prefer: 'oauth' | 'service_account' | None (auto).
    Auto foretrekker OAuth når tilgjengelig.
    """
    mode = prefer or resolve_drive_mode(secrets)
    if mode == "oauth":
        return get_drive_service_oauth(secrets), "oauth"
    if mode == "service_account":
        return get_drive_service_sa(secrets), "service_account"
    raise RuntimeError("Ingen Google Drive-tilkobling konfigurert.")


def connection_status(secrets: Any) -> dict[str, Any]:
    local = load_local_config()
    mode = resolve_drive_mode(secrets)
    # Egen-disk-mappe = eksplisitt valgt i veiviser / oauth-config, ikke gammel SA-mappe.
    oauth_folder = local.get("drive_folder_id") or (
        _safe_secrets_get(secrets, "galleri", "drive_folder_id")
        if _safe_secrets_get(secrets, "galleri", "drive_mode") == "oauth"
        else None
    )
    folder_id = oauth_folder or resolve_folder_id(secrets)
    status = {
        "mode": mode,
        "oauth_client_ready": oauth_client_from_secrets(secrets) is not None,
        "token_present": load_token_dict(secrets) is not None,
        "folder_id": folder_id,
        "folder_name": local.get("drive_folder_name")
        or _safe_secrets_get(secrets, "galleri", "drive_folder_name"),
        "connected_email": local.get("connected_email"),
        "last_backup": local.get("last_backup")
        or _safe_secrets_get(secrets, "galleri", "last_backup"),
        "using_own_drive": mode == "oauth" and bool(oauth_folder),
    }
    return status


def secrets_toml_snippet_for_oauth(
    client_id: str,
    client_secret: str,
    refresh_token: str | None = None,
    folder_id: str | None = None,
    folder_name: str | None = None,
) -> str:
    lines = [
        "[galleri.oauth]",
        f'client_id = "{client_id}"',
        f'client_secret = "{client_secret}"',
    ]
    if refresh_token:
        lines.append(f'refresh_token = "{refresh_token}"')
    lines.append("")
    lines.append("[galleri]")
    if folder_id:
        lines.append(f'drive_folder_id = "{folder_id}"')
    if folder_name:
        escaped = folder_name.replace('"', '\\"')
        lines.append(f'drive_folder_name = "{escaped}"')
    lines.append('drive_mode = "oauth"')
    return "\n".join(lines) + "\n"
