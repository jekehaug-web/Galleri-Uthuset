"""Roller og tilgang for fase 1.

Brukere ligger i Streamlit-secrets (``[[galleri.users]]``), ikke i et
Google-ark. Passordhash hører hjemme sammen med de andre hemmelighetene,
innlogging virker selv om Sheets er nede, og vi skriver ikke til det ekte
arket. Samme funksjoner kan senere lese et ark eller en database.

Besøkende har ingen konto. De er uautentisert og har rollen ``besoker``.

Kunstnernavnet «Hanne» finnes bare som standardkonfigurasjon
(``DEFAULT_ARTIST_ID`` / ``[galleri]``). Tilgang testes på ``artist_id``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import bcrypt
import pandas as pd

ROLE_ADMIN = "admin"
ROLE_KUNSTNER = "kunstner"
ROLE_BESOKER = "besoker"
ROLES = (ROLE_ADMIN, ROLE_KUNSTNER, ROLE_BESOKER)

ROLE_LABELS = {
    ROLE_ADMIN: "administrator",
    ROLE_KUNSTNER: "kunstner",
    ROLE_BESOKER: "besøkende",
}

# Pilotens ene kunstner. Kun standardoppsett — aldri en if-test på navnet.
DEFAULT_ARTIST_ID = "hanne"
DEFAULT_ARTISTS: dict[str, dict[str, Any]] = {
    DEFAULT_ARTIST_ID: {
        "artist_id": DEFAULT_ARTIST_ID,
        "navn": "Hanne",
        "epost": "jensenham@gmail.com",
        "aktiv": True,
    }
}

_BCRYPT_PREFIXES = ("$2a$", "$2b$", "$2y$")
_MIN_PASSWORD_CHARS = 10
# bcrypt bruker bare de første 72 bytene. Vi avviser lengre passord
# i stedet for å lagre en hash av et avkuttet passord.
_MAX_PASSWORD_BYTES = 72

_ROLE_ALIASES = {
    "admin": ROLE_ADMIN,
    "administrator": ROLE_ADMIN,
    "kunstner": ROLE_KUNSTNER,
    "artist": ROLE_KUNSTNER,
    "besoker": ROLE_BESOKER,
    "besøkende": ROLE_BESOKER,
    "besokende": ROLE_BESOKER,
    "visitor": ROLE_BESOKER,
}

_DUMMY_HASH: str | None = None


@dataclass(frozen=True)
class Artist:
    artist_id: str
    navn: str
    epost: str
    aktiv: bool = True


@dataclass(frozen=True)
class User:
    email: str
    role: str
    artist_id: str
    navn: str
    aktiv: bool
    password_hash: str


@dataclass(frozen=True)
class Directory:
    users: tuple[User, ...]
    artists: dict[str, Artist]
    default_artist_id: str
    allowed_emails: frozenset[str]


@dataclass(frozen=True)
class AuthResult:
    user: User | None
    error_code: str


def hash_password(password: str, *, rounds: int = 12) -> str:
    """Lag en bcrypt-hash. Passordet lagres aldri."""
    _validate_password_for_hash(password)
    if rounds < 4:
        raise ValueError("bcrypt-runder må være minst 4")
    digest = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=rounds))
    return digest.decode("utf-8")


def is_bcrypt_hash(value: object) -> bool:
    if not isinstance(value, str):
        return False
    text = value.strip()
    return text.startswith(_BCRYPT_PREFIXES) and len(text) >= 50


def verify_password(password: str, password_hash: str) -> bool:
    if not password or not isinstance(password_hash, str):
        return False
    stored = password_hash.strip()
    if not is_bcrypt_hash(stored):
        return False
    raw = password.encode("utf-8")
    if len(raw) > _MAX_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(raw, stored.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def load_directory(secrets: Any) -> Directory:
    default_artist_id = str(
        _get(secrets, "galleri", "default_artist_id", default=DEFAULT_ARTIST_ID) or DEFAULT_ARTIST_ID
    ).strip() or DEFAULT_ARTIST_ID
    artists = _load_artists(secrets)
    users = _load_users(secrets)
    allowed = frozenset(_parse_email_list(_get(secrets, "galleri", "auth", "allowed_emails")))
    return Directory(
        users=tuple(users),
        artists=artists,
        default_artist_id=default_artist_id,
        allowed_emails=allowed,
    )


def password_method_configured(directory: Directory) -> bool:
    return any(user.aktiv and is_bcrypt_hash(user.password_hash) for user in directory.users)


def find_user(directory: Directory, email: str) -> User | None:
    key = _norm_email(email)
    if not key:
        return None
    for user in directory.users:
        if user.email == key:
            return user
    return None


def authorize_email(directory: Directory, email: str) -> AuthResult:
    """Gi rolle til en allerede identifisert e-post (uten passordsjekk)."""
    key = _norm_email(email)
    if not key:
        return AuthResult(None, "no_such_user")
    if key not in directory.allowed_emails:
        return AuthResult(None, "not_allowed")
    user = find_user(directory, key)
    if user is None:
        return AuthResult(None, "no_such_user")
    if not user.aktiv:
        return AuthResult(None, "inactive")
    if user.role == ROLE_KUNSTNER and not user.artist_id:
        return AuthResult(None, "missing_artist")
    if user.role not in (ROLE_ADMIN, ROLE_KUNSTNER):
        return AuthResult(None, "not_allowed")
    return AuthResult(user, "ok")


def authenticate_password(directory: Directory, email: str, password: str) -> AuthResult:
    key = _norm_email(email)
    user = find_user(directory, key) if key else None
    if user is None or not is_bcrypt_hash(user.password_hash):
        verify_password(password or "x", _dummy_hash())
        return AuthResult(None, "bad_credentials")
    if not verify_password(password, user.password_hash):
        return AuthResult(None, "bad_credentials")
    result = authorize_email(directory, key)
    if result.user is None:
        return AuthResult(None, result.error_code)
    return result


def denial_message(result: AuthResult, *, email: str = "", google: bool = False) -> str:
    """Norsk feilmelding. Passordfeil er alltid generell."""
    if not google:
        return "Feil e-post eller passord."
    shown = _norm_email(email) or "denne kontoen"
    if result.error_code == "not_allowed":
        return (
            f"Kontoen «{shown}» har ikke tilgang. "
            "Be Johnny legge e-posten i allowed_emails."
        )
    if result.error_code == "no_such_user":
        return (
            f"Kontoen «{shown}» er ikke registrert med en rolle. "
            "Be Johnny legge den inn under [[galleri.users]]."
        )
    if result.error_code == "inactive":
        return f"Kontoen «{shown}» er deaktivert."
    if result.error_code == "missing_artist":
        return "Kunstnerkontoen mangler artist_id. Be Johnny rette brukeren i secrets."
    return "Innloggingen ble avvist."


def can_access_workspace(user: User | None) -> bool:
    if user is None or not user.aktiv:
        return False
    if user.role == ROLE_ADMIN:
        return True
    if user.role == ROLE_KUNSTNER:
        return bool(user.artist_id)
    return False


def can_edit_artwork(user: User | None, artist_id: object, *, default_artist_id: str) -> bool:
    """Om brukeren kan se og endre et verk i kunstnerportalen.

    Tom ``artist_id`` (rader fra før kolonnen fantes) tilhører
    standardkunstneren, så den ene pilot-kunstneren ser dem. En senere
    kunstner gjør det ikke. Admin ser alt. Besøkende redigerer ingenting.
    Offentlig visning bruker ikke denne funksjonen.
    """
    if not can_access_workspace(user):
        return False
    assert user is not None
    if user.role == ROLE_ADMIN:
        return True
    aid = _norm_artist_id(artist_id)
    if aid:
        return aid == user.artist_id
    return bool(default_artist_id) and user.artist_id == default_artist_id


def filter_dataframe(df: pd.DataFrame, user: User, *, default_artist_id: str) -> pd.DataFrame:
    if user.role == ROLE_ADMIN:
        return df
    if df is None or df.empty:
        return df
    if "artist_id" not in df.columns:
        values: list[object] = [""] * len(df)
    else:
        values = df["artist_id"].tolist()
    mask = [can_edit_artwork(user, value, default_artist_id=default_artist_id) for value in values]
    return df.loc[mask].copy()


def artist_display_name(directory: Directory, artist_id: str, fallback: str = "") -> str:
    artist = directory.artists.get(artist_id)
    if artist and artist.navn:
        return artist.navn
    return fallback or artist_id


def artist_label(directory: Directory, artist_id: str) -> str:
    name = artist_display_name(directory, artist_id, fallback="")
    if not name or name == artist_id:
        return artist_id
    return f"{name} ({artist_id})"


def artist_choice_ids(directory: Directory, current: str = "") -> list[str]:
    ids = list(directory.artists.keys())
    if directory.default_artist_id and directory.default_artist_id not in ids:
        ids.insert(0, directory.default_artist_id)
    current = _norm_artist_id(current)
    if current and current not in ids:
        ids.append(current)
    if not ids:
        ids = [directory.default_artist_id or DEFAULT_ARTIST_ID]
    return ids


def assign_artist(
    fields: dict[str, Any],
    *,
    actor: User,
    directory: Directory,
    chosen_artist_id: str | None = None,
    existing_artist_id: str = "",
) -> dict[str, Any]:
    """Sett ``artist_id`` ut fra rollen. Kunstner kan ikke bytte kunstner."""
    if not can_access_workspace(actor):
        raise PermissionError("Rollen kan ikke registrere verk")
    out = dict(fields)
    if actor.role == ROLE_KUNSTNER:
        out["artist_id"] = actor.artist_id
        out["Kunstner"] = artist_display_name(directory, actor.artist_id, fallback=actor.navn)
        return out
    aid = _norm_artist_id(chosen_artist_id) or _norm_artist_id(existing_artist_id)
    if not aid:
        aid = directory.default_artist_id
    out["artist_id"] = aid
    if not str(out.get("Kunstner") or "").strip():
        out["Kunstner"] = artist_display_name(directory, aid, fallback=aid)
    return out


def role_label(role: str) -> str:
    return ROLE_LABELS.get(role, role)


def _validate_password_for_hash(password: str) -> None:
    if not isinstance(password, str) or not password:
        raise ValueError("Passordet er tomt")
    if len(password) < _MIN_PASSWORD_CHARS:
        raise ValueError(f"Passordet må ha minst {_MIN_PASSWORD_CHARS} tegn")
    if len(password.encode("utf-8")) > _MAX_PASSWORD_BYTES:
        raise ValueError(f"Passordet kan være høyst {_MAX_PASSWORD_BYTES} byte")


def _dummy_hash() -> str:
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = bcrypt.hashpw(b"galleri-uthuset-dummy", bcrypt.gensalt(rounds=4)).decode("utf-8")
    return _DUMMY_HASH


def _norm_email(value: object) -> str:
    return str(value or "").strip().lower()


def _norm_artist_id(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and math.isnan(value):
        return ""
    text = str(value).strip()
    if text.lower() in {"nan", "none"}:
        return ""
    return text


def _as_bool(value: object, default: bool = True) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"", "none"}:
        return default
    if text in {"1", "true", "ja", "yes", "y", "on"}:
        return True
    if text in {"0", "false", "nei", "no", "n", "off"}:
        return False
    return default


def _get(obj: Any, *keys: str, default: Any = None) -> Any:
    cur = obj
    try:
        for key in keys:
            if cur is None:
                return default
            cur = cur[key]
        return cur
    except Exception:
        return default


def _as_mapping(value: Any) -> dict[str, Any] | None:
    if isinstance(value, Mapping):
        return {str(key): value[key] for key in value.keys()}
    return None


def _iter_records(raw: Any) -> list[tuple[str, dict[str, Any]]]:
    if raw is None:
        return []
    mapping = _as_mapping(raw)
    if mapping is not None:
        if _looks_like_record(mapping):
            return [("", mapping)]
        records: list[tuple[str, dict[str, Any]]] = []
        for key, value in mapping.items():
            child = _as_mapping(value)
            if child is not None:
                records.append((str(key), child))
        return records
    if isinstance(raw, Sequence) and not isinstance(raw, (str, bytes)):
        records = []
        for index, value in enumerate(raw):
            child = _as_mapping(value)
            if child is not None:
                records.append((str(index), child))
        return records
    return []


def _looks_like_record(mapping: Mapping[str, Any]) -> bool:
    keys = {str(key).lower() for key in mapping.keys()}
    return bool(keys & {"email", "e-post", "epost", "rolle", "role", "navn", "artist_id", "password_hash"})


def _first(record: Mapping[str, Any], *names: str, default: Any = None) -> Any:
    lowered = {str(key).lower(): value for key, value in record.items()}
    for name in names:
        if name.lower() in lowered:
            return lowered[name.lower()]
    return default


def _parse_email_list(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        return [_norm_email(part) for part in raw.split(",") if _norm_email(part)]
    if isinstance(raw, Sequence) and not isinstance(raw, (str, bytes)):
        return [_norm_email(part) for part in raw if _norm_email(part)]
    return []


def _load_artists(secrets: Any) -> dict[str, Artist]:
    artists: dict[str, Artist] = {}
    for key, record in DEFAULT_ARTISTS.items():
        artists[key] = Artist(
            artist_id=key,
            navn=str(record.get("navn") or key),
            epost=_norm_email(record.get("epost")),
            aktiv=_as_bool(record.get("aktiv"), default=True),
        )
    raw = _get(secrets, "galleri", "artists")
    for key, record in _iter_records(raw):
        artist_id = _norm_artist_id(_first(record, "artist_id", default=key)) or key
        if not artist_id:
            continue
        previous = artists.get(artist_id)
        navn = str(_first(record, "navn", "name", default="") or "").strip()
        epost = _norm_email(_first(record, "epost", "e-post", "email", default=""))
        artists[artist_id] = Artist(
            artist_id=artist_id,
            navn=navn or (previous.navn if previous else artist_id),
            epost=epost or (previous.epost if previous else ""),
            aktiv=_as_bool(_first(record, "aktiv", "active"), default=True if previous is None else previous.aktiv),
        )
    return artists


def _load_users(secrets: Any) -> list[User]:
    raw = _get(secrets, "galleri", "users")
    users: list[User] = []
    seen: set[str] = set()
    for key, record in _iter_records(raw):
        email = _norm_email(_first(record, "email", "e-post", "epost", default=""))
        if not email or email in seen:
            continue
        role = _ROLE_ALIASES.get(str(_first(record, "rolle", "role", default="")).strip().lower())
        if role not in (ROLE_ADMIN, ROLE_KUNSTNER):
            continue
        artist_id = _norm_artist_id(_first(record, "artist_id", default=""))
        navn = str(_first(record, "navn", "name", default="") or "").strip() or email
        password_hash = str(_first(record, "password_hash", default="") or "").strip()
        users.append(
            User(
                email=email,
                role=role,
                artist_id=artist_id,
                navn=navn,
                aktiv=_as_bool(_first(record, "aktiv", "active"), default=True),
                password_hash=password_hash,
            )
        )
        seen.add(email)
    return users
