"""Google Drive-tilkobling for Hannes egen konto (OAuth) med fallback til service account."""

from __future__ import annotations

import base64
import datetime as dt
import json
import secrets as pysecrets
import tomllib
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, urlunparse

from google.auth.transport.requests import Request
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

ROOT = Path(__file__).resolve().parent
STREAMLIT_DIR = ROOT / ".streamlit"
TOKEN_PATH = STREAMLIT_DIR / "drive_token.json"
LOCAL_CONFIG_PATH = STREAMLIT_DIR / "galleri_local.toml"
PENDING_OAUTH_PATH = STREAMLIT_DIR / "drive_oauth_pending.json"

# Begrenset nok til arkivbruk, bred nok til å velge eksisterende mappe.
DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive"]

FOLDER_MIME = "application/vnd.google-apps.folder"
DEFAULT_ARCHIVE_NAME = "Bildearkiv – Galleri Uthuset"

GOOGLE_OIDC_METADATA_URL = (
    "https://accounts.google.com/.well-known/openid-configuration"
)
DRIVE_OAUTH_STATE_PREFIX = "galleri-drive."
DEFAULT_DRIVE_REDIRECT_URI = "http://localhost:8501/"
STREAMLIT_LOGIN_CALLBACK_SUFFIX = "/oauth2callback"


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


def query_value(params: Any, key: str) -> str | None:
    """Hent én query-verdi som streng (Streamlit kan gi liste i eldre versjoner)."""
    if params is None:
        return None
    try:
        raw = params.get(key)
    except Exception:
        raw = None
    if raw is None:
        return None
    if isinstance(raw, (list, tuple)):
        raw = raw[0] if raw else None
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None


def _oauth_client_pair(client_id: Any, client_secret: Any) -> dict[str, str] | None:
    if not client_id or not client_secret:
        return None
    return {
        "client_id": str(client_id),
        "client_secret": str(client_secret),
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
    }


def oauth_client_from_secrets(secrets: Any) -> dict[str, str] | None:
    """
    Disk-OAuth-klient.

    Prioritet: [galleri.oauth] → flat [oauth] → [auth] → [auth.google].
    Gjenbruk av [auth] tar bare client_id/secret — aldri app-login sin
    redirect_uri (/oauth2callback) og aldri Drive-scope inn i st.login.
    """
    pair = _oauth_client_pair(
        _safe_secrets_get(secrets, "galleri", "oauth", "client_id"),
        _safe_secrets_get(secrets, "galleri", "oauth", "client_secret"),
    )
    if pair:
        return pair
    pair = _oauth_client_pair(
        _safe_secrets_get(secrets, "oauth", "client_id"),
        _safe_secrets_get(secrets, "oauth", "client_secret"),
    )
    if pair:
        return pair
    pair = _oauth_client_pair(
        _safe_secrets_get(secrets, "auth", "client_id"),
        _safe_secrets_get(secrets, "auth", "client_secret"),
    )
    if pair:
        return pair
    return _oauth_client_pair(
        _safe_secrets_get(secrets, "auth", "google", "client_id"),
        _safe_secrets_get(secrets, "auth", "google", "client_secret"),
    )


def missing_drive_oauth_message(secrets: Any) -> str | None:
    if oauth_client_from_secrets(secrets) is not None:
        return None
    return (
        "Mangler OAuth-nøkler for Disk. Legg inn `client_id` og `client_secret` "
        "under `[galleri.oauth]`. Hvis Google-pålogging allerede bruker samme "
        "Web-klient, kan Disk-flyten gjenbruke `[auth]` — men Disk trenger egen "
        "omdirigeringsadresse (appens rot, ikke `/oauth2callback`)."
    )


def is_streamlit_login_callback_path(path: str | None) -> bool:
    if not path:
        return False
    cleaned = str(path).split("?", 1)[0].rstrip("/")
    return cleaned.endswith(STREAMLIT_LOGIN_CALLBACK_SUFFIX)


def _redirect_path_has_login_callback(uri: str) -> bool:
    path = (urlparse(uri).path or "").rstrip("/")
    return path.endswith(STREAMLIT_LOGIN_CALLBACK_SUFFIX)


def normalize_drive_redirect_uri(uri: str | None) -> str:
    """Disk-callback skal treffe app-roten med skråstrek, aldri /oauth2callback."""
    text = (uri or "").strip()
    if not text:
        return DEFAULT_DRIVE_REDIRECT_URI
    if _redirect_path_has_login_callback(text):
        raise ValueError(
            "Disk-innlogging kan ikke bruke `/oauth2callback`. "
            "Den adressen er forbeholdt Google-pålogging i appen. "
            "Bruk appens rot, for eksempel `http://localhost:8501/`."
        )
    parsed = urlparse(text)
    path = parsed.path or "/"
    if not path.endswith("/"):
        path = path + "/"
    return urlunparse((parsed.scheme, parsed.netloc, path, "", "", ""))


def drive_redirect_from_auth_redirect(auth_redirect: str | None) -> str | None:
    """Utled Disk-rot fra app-login sin /oauth2callback-adresse."""
    if not auth_redirect:
        return None
    text = str(auth_redirect).strip()
    suffix = STREAMLIT_LOGIN_CALLBACK_SUFFIX
    if text.endswith(suffix):
        base = text[: -len(suffix)]
        return normalize_drive_redirect_uri(base or DEFAULT_DRIVE_REDIRECT_URI)
    if text.endswith(suffix + "/"):
        base = text[: -len(suffix + "/")]
        return normalize_drive_redirect_uri(base or DEFAULT_DRIVE_REDIRECT_URI)
    return None


def resolve_drive_redirect_uri(
    secrets: Any,
    *,
    session_value: str | None = None,
    local_value: str | None = None,
) -> str:
    """Finn Disk redirect_uri. Session alene er ikke nok etter Google-redirect."""
    candidates = [
        session_value,
        _safe_secrets_get(secrets, "galleri", "oauth", "redirect_uri"),
        _safe_secrets_get(secrets, "oauth", "redirect_uri"),
        local_value,
        drive_redirect_from_auth_redirect(
            _safe_secrets_get(secrets, "auth", "redirect_uri")
        ),
        DEFAULT_DRIVE_REDIRECT_URI,
    ]
    last_error: Exception | None = None
    for raw in candidates:
        if not raw:
            continue
        try:
            return normalize_drive_redirect_uri(str(raw))
        except ValueError as err:
            last_error = err
            continue
    if last_error:
        raise last_error
    return DEFAULT_DRIVE_REDIRECT_URI


def encode_drive_oauth_state(nonce: str, redirect_uri: str) -> str:
    packed = (
        base64.urlsafe_b64encode(redirect_uri.encode("utf-8"))
        .decode("ascii")
        .rstrip("=")
    )
    return f"{DRIVE_OAUTH_STATE_PREFIX}{nonce}.{packed}"


def decode_drive_oauth_state(state: str | None) -> dict[str, str] | None:
    if not state:
        return None
    text = str(state)
    if not text.startswith(DRIVE_OAUTH_STATE_PREFIX):
        return None
    rest = text[len(DRIVE_OAUTH_STATE_PREFIX) :]
    if "." not in rest:
        return None
    nonce, packed = rest.split(".", 1)
    if not nonce or not packed:
        return None
    pad = "=" * (-len(packed) % 4)
    try:
        redirect = base64.urlsafe_b64decode(packed + pad).decode("utf-8")
    except Exception:
        return None
    return {"nonce": nonce, "redirect_uri": redirect}


def save_pending_oauth(pending: dict[str, Any]) -> Path:
    STREAMLIT_DIR.mkdir(parents=True, exist_ok=True)
    PENDING_OAUTH_PATH.write_text(
        json.dumps(pending, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return PENDING_OAUTH_PATH


def load_pending_oauth() -> dict[str, Any] | None:
    if not PENDING_OAUTH_PATH.exists():
        return None
    try:
        data = json.loads(PENDING_OAUTH_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def clear_pending_oauth() -> None:
    if PENDING_OAUTH_PATH.exists():
        PENDING_OAUTH_PATH.unlink()


def is_drive_oauth_callback(
    query: Any,
    *,
    path: str | None = None,
    pending: dict[str, Any] | None = None,
) -> bool:
    """True når URL-en er Disk-callback, ikke Streamlit /oauth2callback."""
    if is_streamlit_login_callback_path(path):
        return False
    code = query_value(query, "code")
    error = query_value(query, "error")
    state = query_value(query, "state")
    if not code and not error:
        return False
    if decode_drive_oauth_state(state):
        return True
    pending = pending if pending is not None else load_pending_oauth()
    if pending and (code or error):
        pending_state = str(pending.get("state") or "")
        if not state or state == pending_state:
            return True
    return False


def resolve_callback_redirect_uri(
    *,
    state: str | None,
    pending: dict[str, Any] | None,
    secrets: Any,
    session_value: str | None = None,
    local_value: str | None = None,
) -> str:
    decoded = decode_drive_oauth_state(state)
    if decoded and decoded.get("redirect_uri"):
        return normalize_drive_redirect_uri(decoded["redirect_uri"])
    if pending and pending.get("redirect_uri"):
        return normalize_drive_redirect_uri(str(pending["redirect_uri"]))
    return resolve_drive_redirect_uri(
        secrets, session_value=session_value, local_value=local_value
    )


def norwegian_oauth_error(err: Exception | str) -> str:
    text = str(err)
    low = text.lower()
    if "redirect_uri" in low or "redirect uri" in low:
        return (
            "Google avviste omdirigeringsadressen. Disk-innlogging må bruke "
            "appens rot (med skråstrek til slutt), for eksempel "
            "`https://DIN-APP.streamlit.app/`. `/oauth2callback` gjelder bare "
            "Google-pålogging i appen. Registrer Disk-adressen i Google Cloud."
        )
    if "invalid_client" in low:
        return (
            "Google fant ikke OAuth-klienten. Sjekk `client_id` og "
            "`client_secret` i secrets, og at Disk-redirect matcher Google Cloud."
        )
    if "invalid_grant" in low:
        return (
            "Google-koden er utløpt eller allerede brukt. "
            "Start Disk-innlogging på nytt fra veiviseren."
        )
    if "refresh_token" in low:
        return (
            "Google ga ikke refresh_token. Start innlogging på nytt og godta "
            "tilgangen. Fjern eventuelt gammel app-tilgang under Google-konto "
            "→ Sikkerhet → Tredjepartsapper."
        )
    return f"Kunne ikke fullføre Disk-innlogging: {text}"


def begin_drive_oauth(client: dict[str, str], redirect_uri: str) -> dict[str, Any]:
    """Start Disk-OAuth: lagre state, redirect_uri og PKCE før Google-redirect."""
    redirect_uri = normalize_drive_redirect_uri(redirect_uri)
    nonce = pysecrets.token_urlsafe(16)
    state = encode_drive_oauth_state(nonce, redirect_uri)
    flow = build_oauth_flow(client, redirect_uri)
    auth_url = auth_url_for_flow(flow, state=state)
    pending = {
        "state": state,
        "nonce": nonce,
        "redirect_uri": redirect_uri,
        "code_verifier": flow.code_verifier,
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
    save_pending_oauth(pending)
    try:
        save_local_config({"oauth_redirect_uri": redirect_uri})
    except Exception:
        pass
    return {**pending, "auth_url": auth_url}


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


def build_oauth_flow(
    client: dict[str, str],
    redirect_uri: str,
    *,
    code_verifier: str | None = None,
) -> Flow:
    redirect_uri = normalize_drive_redirect_uri(redirect_uri)
    client_config = {
        "web": {
            "client_id": client["client_id"],
            "client_secret": client["client_secret"],
            "auth_uri": client["auth_uri"],
            "token_uri": client["token_uri"],
            "redirect_uris": [redirect_uri],
        }
    }
    kwargs: dict[str, Any] = {
        "scopes": DRIVE_SCOPES,
        "redirect_uri": redirect_uri,
    }
    if code_verifier:
        kwargs["code_verifier"] = code_verifier
        kwargs["autogenerate_code_verifier"] = False
    return Flow.from_client_config(client_config, **kwargs)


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


def exchange_code(
    flow: Flow,
    code: str,
    *,
    code_verifier: str | None = None,
) -> Credentials:
    if code_verifier:
        flow.code_verifier = code_verifier
        flow.autogenerate_code_verifier = False
    flow.fetch_token(code=code.strip())
    return flow.credentials


def complete_drive_oauth_callback(
    *,
    secrets: Any,
    query: Any,
    path: str | None = None,
    pending: dict[str, Any] | None = None,
    session_redirect: str | None = None,
    local_redirect: str | None = None,
    exchange_fn=None,
    fetch_email_fn=None,
) -> dict[str, Any]:
    """
    Bytt Disk-callback mot token uten Streamlit-UI.
    Returnerer {handled, ok, error, email, refresh_token_missing, redirect_uri}.
    """
    pending = pending if pending is not None else load_pending_oauth()
    result: dict[str, Any] = {
        "handled": False,
        "ok": False,
        "error": None,
        "email": None,
        "refresh_token_missing": False,
        "redirect_uri": None,
    }
    if not is_drive_oauth_callback(query, path=path, pending=pending):
        return result

    result["handled"] = True
    oauth_error = query_value(query, "error")
    if oauth_error:
        desc = query_value(query, "error_description") or oauth_error
        result["error"] = norwegian_oauth_error(desc)
        return result

    code = query_value(query, "code")
    state = query_value(query, "state")
    client = oauth_client_from_secrets(secrets)
    if not client:
        result["error"] = missing_drive_oauth_message(secrets)
        return result

    try:
        redirect_uri = resolve_callback_redirect_uri(
            state=state,
            pending=pending,
            secrets=secrets,
            session_value=session_redirect,
            local_value=local_redirect,
        )
    except ValueError as err:
        result["error"] = str(err)
        return result
    result["redirect_uri"] = redirect_uri

    decoded = decode_drive_oauth_state(state)
    if pending and pending.get("state") and state and state != pending.get("state"):
        if not decoded:
            result["error"] = (
                "Disk-innloggingen stemte ikke med den startede økten. "
                "Start innlogging på nytt fra veiviseren."
            )
            return result

    code_verifier = None
    if pending:
        code_verifier = pending.get("code_verifier")
    if not code_verifier:
        result["error"] = (
            "Disk-innloggingen mistet sikkerhetsnøkkelen etter Google-redirect. "
            "Start innlogging på nytt fra veiviseren."
        )
        return result

    try:
        flow = build_oauth_flow(client, redirect_uri, code_verifier=str(code_verifier))
        if exchange_fn is None:
            creds = exchange_code(flow, str(code), code_verifier=str(code_verifier))
        else:
            creds = exchange_fn(flow, str(code), str(code_verifier))
        token_data = credentials_to_token_dict(creds, client)
        if not token_data.get("refresh_token"):
            result["refresh_token_missing"] = True
            result["error"] = (
                "Google ga ikke refresh_token, så Disk-koblingen blir ikke varig. "
                "Start innlogging på nytt og godta tilgangen. Fjern eventuelt "
                "gammel app-tilgang under Google-konto → Sikkerhet → Tredjepartsapper."
            )
            # Lagre likevel access token lokalt, men merk at Cloud trenger refresh.
        save_token_dict(token_data)
        email = None
        if fetch_email_fn is not None:
            email = fetch_email_fn()
        else:
            try:
                service, _ = get_drive_service(secrets, prefer="oauth")
                email = get_user_email(service)
            except Exception:
                email = None
        save_local_config(
            {
                "drive_mode": "oauth",
                "connected_email": email or "",
                "oauth_redirect_uri": redirect_uri,
            }
        )
        result["email"] = email
        result["ok"] = not result["refresh_token_missing"]
        if result["ok"]:
            result["error"] = None
        clear_pending_oauth()
        return result
    except Exception as err:
        result["error"] = norwegian_oauth_error(err)
        return result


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
