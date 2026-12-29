"""Bildelager for Galleri Uthuset.

Midlertidig primærlager til produksjonsversjonen: kunstnerens egen
Google Disk via eksisterende OAuth-veiviser (samme kobling som tidligere
valgfri backup). Når Disk er koblet og en mappe er valgt, lastes nye
bilder dit.

Reserve: lokal ``.streamlit/media/``. Fungerer lokalt, men er **ikke**
varig på Streamlit Cloud (ephemeral disk).

Service account + Shared Drive beholdes som alternativt app-lager når
Disk ikke er koblet og ``galleri.shared_drive_id`` er satt. Service
account har ikke kvote på vanlig Min disk.
"""

from __future__ import annotations

import io
import mimetypes
import os
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from googleapiclient.http import MediaIoBaseUpload

import drive_auth as da

ROOT = Path(__file__).resolve().parent
LOCAL_MEDIA_DIR = da.STREAMLIT_DIR / "media"
APP_FOLDER_NAME = "Galleri Uthuset – App-lager"
LOCAL_REF_PREFIX = "local:"

# Eksisterende bildemappe fra kildeoversikt / setup-script — ikke ny ID.
KNOWN_BILDER_FOLDER_ID = "1jeRkZ9vFOAJs3CtJkdXM3J9hlwQtxudJ"
KNOWN_BILDER_FOLDER_NAME = "Galleri_Uthuset_Bilder"

DRIVE_NOT_CONNECTED_NO = (
    "Google Disk er **ikke koblet**. Bilder lagres lokalt som reserve "
    "(`.streamlit/media/`). Det er greit på denne maskinen, men **ikke varig** "
    "på Streamlit Cloud. Koble Disk under fanen **Disk** (samme veiviser som før) "
    "så opplastede bilder ligger på kunstnerens egen Disk til produksjonsversjonen er klar."
)

DRIVE_MISSING_FOLDER_NO = (
    "Google-kontoen er innlogget, men ingen Disk-mappe er valgt. "
    "Velg den eksisterende mappen **Galleri_Uthuset_Bilder** (eller en annen mappe) "
    "i veiviseren under **Disk**. Inntil da lagres bilder lokalt som reserve."
)


def is_streamlit_cloud() -> bool:
    """True på Streamlit Community Cloud (ephemeral lokal disk)."""
    if Path("/mount/src").exists():
        return True
    return bool(os.environ.get("STREAMLIT_SHARING_MODE"))


@dataclass
class StorageStatus:
    backend: str  # "oauth_drive" | "service_account_drive" | "local" | "none"
    folder_id: str | None
    folder_name: str | None
    durable: bool
    message: str
    detail: str | None = None
    backup_ready: bool = False
    shared_drive_id: str | None = None
    using_shared_drive: bool = False
    drive_connected: bool = False


SA_QUOTA_GUIDANCE_NO = (
    "Service account har **ingen egen Drive-kvote** på vanlig Min disk. "
    "Til produksjonsversjonen er klar: koble **kunstnerens egen Disk** under fanen **Disk**. "
    "Alternativt kan Johnny sette opp Shared Drive:\n"
    "1) Opprette en **Shared Drive**, legge til service account-e-posten "
    "(f.eks. Content manager), og sette `galleri.shared_drive_id` "
    "(evt. `app_storage_folder_id`) i Secrets.\n"
    "Uten Disk-kobling og uten Shared Drive faller appen tilbake til **lokalt lager** "
    "(`.streamlit/media/` + `verk_local.json`) — ikke varig på Streamlit Cloud."
)


def is_sa_storage_quota_error(err: BaseException) -> bool:
    text = str(err).lower()
    return (
        "storage quota" in text
        or "service accounts do not have storage quota" in text
        or ("403" in text and "quota" in text)
    )


def resolve_shared_drive_id(secrets: Any) -> str | None:
    local = da.load_local_config()
    for key in ("shared_drive_id", "app_shared_drive_id"):
        if local.get(key):
            return str(local[key])
    for key in ("shared_drive_id", "app_shared_drive_id"):
        val = da._safe_secrets_get(secrets, "galleri", key)
        if val:
            return str(val)
    return None


def _guess_mimetype(filename: str | None, fallback: str = "image/jpeg") -> str:
    if not filename:
        return fallback
    guessed, _ = mimetypes.guess_type(filename)
    if guessed and guessed.startswith("image/"):
        return guessed
    lower = filename.lower()
    if lower.endswith(".png"):
        return "image/png"
    if lower.endswith(".webp"):
        return "image/webp"
    if lower.endswith((".jpg", ".jpeg")):
        return "image/jpeg"
    return fallback


def _safe_filename(name: str) -> str:
    base = Path(name).name.strip() or "bilde"
    cleaned = re.sub(r"[^\w.\-]+", "_", base, flags=re.UNICODE)
    return cleaned[:120] or f"bilde_{uuid.uuid4().hex[:8]}.jpg"


def service_account_configured(secrets: Any) -> bool:
    try:
        info = secrets["connections"]["gsheets"]
        return bool(info.get("client_email") or info.get("private_key"))
    except Exception:
        return False


def resolve_app_folder_id(secrets: Any) -> str | None:
    """Mappe for app-eiet lager (ikke nødvendigvis Hannes egen Disk)."""
    local = da.load_local_config()
    for key in ("app_storage_folder_id", "sa_drive_folder_id"):
        if local.get(key):
            return str(local[key])
    for key in ("app_storage_folder_id", "sa_drive_folder_id"):
        val = da._safe_secrets_get(secrets, "galleri", key)
        if val:
            return str(val)
    # Legacy: eksplisitt SA-mappe under drive_folder_id uten oauth-modus
    mode = da._safe_secrets_get(secrets, "galleri", "drive_mode")
    folder = da._safe_secrets_get(secrets, "galleri", "drive_folder_id")
    if folder and mode != "oauth":
        return str(folder)
    return None


def resolve_user_drive_folder(secrets: Any, drive_service=None) -> dict[str, str] | None:
    """Mappe på kunstnerens Disk: veiviser/secrets først, deretter kjent bildemappe."""
    folder_id = da.resolve_folder_id(secrets)
    local = da.load_local_config()
    folder_name = local.get("drive_folder_name") or da._safe_secrets_get(
        secrets, "galleri", "drive_folder_name"
    )
    if folder_id:
        if drive_service is not None:
            meta = da.get_folder_meta(drive_service, folder_id)
            if meta:
                return meta
            return None
        return {"id": str(folder_id), "name": str(folder_name or folder_id)}

    if drive_service is None:
        return None
    meta = da.get_folder_meta(drive_service, KNOWN_BILDER_FOLDER_ID)
    if not meta:
        return None
    try:
        da.save_local_config(
            {
                "drive_folder_id": meta["id"],
                "drive_folder_name": meta["name"],
                "drive_mode": "oauth",
            }
        )
    except Exception:
        pass
    return meta


def oauth_drive_ready(secrets: Any) -> bool:
    return da.resolve_drive_mode(secrets) == "oauth" and bool(da.load_token_dict(secrets))


def probe_oauth_storage(secrets: Any, drive_service=None) -> StorageStatus | None:
    """Primærlager på egen Disk når OAuth er koblet og mappen er tilgjengelig."""
    if not oauth_drive_ready(secrets):
        return None

    service = drive_service
    if service is None:
        try:
            service = da.get_drive_service_oauth(secrets)
        except Exception as err:
            return StorageStatus(
                backend="local",
                folder_id=None,
                folder_name=str(LOCAL_MEDIA_DIR),
                durable=False,
                message=(
                    "Google Disk-innlogging feilet. Bilder lagres lokalt som reserve. "
                    "Kjør Disk-veiviseren på nytt."
                ),
                detail=str(err),
                backup_ready=False,
                drive_connected=False,
            )

    folder = resolve_user_drive_folder(secrets, service)
    if not folder:
        configured = da.resolve_folder_id(secrets)
        return StorageStatus(
            backend="local",
            folder_id=None,
            folder_name=str(LOCAL_MEDIA_DIR),
            durable=False,
            message=DRIVE_MISSING_FOLDER_NO
            if not configured
            else (
                "Fant ikke den valgte Disk-mappen. Sjekk tilgang, eller velg mappe på nytt "
                "under **Disk**. Bilder lagres lokalt som reserve."
            ),
            backup_ready=False,
            drive_connected=True,
        )

    return StorageStatus(
        backend="oauth_drive",
        folder_id=folder["id"],
        folder_name=folder.get("name"),
        durable=True,
        message=(
            f"Bilder lagres midlertidig på Google Disk i mappen "
            f"«{folder.get('name') or folder['id']}» til produksjonsversjonen er klar."
        ),
        detail=folder.get("name"),
        backup_ready=True,
        drive_connected=True,
    )


def _find_folder_by_name(
    drive_service,
    name: str,
    *,
    shared_drive_id: str | None = None,
) -> dict[str, str] | None:
    safe = name.replace("\\", "\\\\").replace("'", "\\'")
    parent = shared_drive_id or "root"
    query = (
        f"name = '{safe}' and mimeType = '{da.FOLDER_MIME}' "
        f"and trashed = false and '{parent}' in parents"
    )
    kwargs: dict[str, Any] = {
        "q": query,
        "pageSize": 5,
        "fields": "files(id,name)",
        "spaces": "drive",
        "supportsAllDrives": True,
        "includeItemsFromAllDrives": True,
    }
    if shared_drive_id:
        kwargs["corpora"] = "drive"
        kwargs["driveId"] = shared_drive_id
    try:
        result = drive_service.files().list(**kwargs).execute()
        files = result.get("files") or []
        if files:
            return {"id": files[0]["id"], "name": files[0]["name"]}
    except Exception:
        return None
    return None


def ensure_app_folder(drive_service, secrets: Any) -> dict[str, str]:
    """Hent eller opprett app-lager-mappe (helst på Shared Drive for SA)."""
    shared_drive_id = resolve_shared_drive_id(secrets)
    existing_id = resolve_app_folder_id(secrets)
    if existing_id:
        meta = da.get_folder_meta(drive_service, existing_id, supports_all_drives=True)
        if meta:
            return meta
        # ID finnes i config men er utilgjengelig — fall gjennom til ny mappe

    found = _find_folder_by_name(
        drive_service,
        APP_FOLDER_NAME,
        shared_drive_id=shared_drive_id,
    )
    if found:
        da.save_local_config(
            {
                "app_storage_folder_id": found["id"],
                "app_storage_folder_name": found["name"],
            }
        )
        return found

    parent = shared_drive_id  # None → vanlig My Drive (kan feile med SA-kvote)
    created = da.create_archive_folder(
        drive_service,
        APP_FOLDER_NAME,
        parent_id=parent,
        supports_all_drives=True,
    )
    da.save_local_config(
        {
            "app_storage_folder_id": created["id"],
            "app_storage_folder_name": created["name"],
        }
    )
    return created


def _set_anyone_reader(drive_service, file_id: str) -> None:
    """Gjør fil lesbar via link slik at Drive-thumbnail fungerer i galleriet."""
    try:
        drive_service.permissions().create(
            fileId=file_id,
            body={"type": "anyone", "role": "reader"},
            fields="id",
            supportsAllDrives=True,
        ).execute()
    except Exception:
        # Ikke kritisk for lagring — galleri kan fortsatt feile på thumbnail
        pass


def upload_to_drive(
    drive_service,
    folder_id: str,
    data: bytes,
    filename: str,
    *,
    mimetype: str | None = None,
    make_public: bool = True,
    supports_all_drives: bool = True,
) -> str:
    mime = mimetype or _guess_mimetype(filename)
    file_metadata = {"name": _safe_filename(filename), "parents": [folder_id]}
    media = MediaIoBaseUpload(io.BytesIO(data), mimetype=mime, resumable=False)
    created = (
        drive_service.files()
        .create(
            body=file_metadata,
            media_body=media,
            fields="id",
            supportsAllDrives=supports_all_drives,
        )
        .execute()
    )
    file_id = created["id"]
    if make_public:
        _set_anyone_reader(drive_service, file_id)
    return file_id


def save_local(data: bytes, filename: str) -> str:
    LOCAL_MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    safe = _safe_filename(filename)
    # Unik suffix for å unngå kollisjon
    stem = Path(safe).stem
    suffix = Path(safe).suffix or ".jpg"
    unique = f"{stem}_{uuid.uuid4().hex[:10]}{suffix}"
    path = LOCAL_MEDIA_DIR / unique
    path.write_bytes(data)
    return f"{LOCAL_REF_PREFIX}{unique}"


def is_local_ref(bilde_id: object) -> bool:
    return isinstance(bilde_id, str) and bilde_id.startswith(LOCAL_REF_PREFIX)


def local_path_for(bilde_id: str) -> Path | None:
    if not is_local_ref(bilde_id):
        return None
    name = bilde_id[len(LOCAL_REF_PREFIX) :]
    if not name or "/" in name or "\\" in name or ".." in name:
        return None
    return LOCAL_MEDIA_DIR / name


def drive_thumbnail_url(file_id: str, width: int = 600) -> str:
    return f"https://drive.google.com/thumbnail?id={file_id}&sz=w{width}"


def resolve_display_image(bilde_id: object) -> tuple[str, Any]:
    """
    Returner (kind, value) for st.image:
    - ("url", https://...)
    - ("path", Path)
    - ("missing", None)
    """
    if bilde_id is None:
        return "missing", None
    text = str(bilde_id).strip()
    if not text or text.lower() == "nan":
        return "missing", None
    if is_local_ref(text):
        path = local_path_for(text)
        if path is not None and path.is_file():
            return "path", path
        return "missing", None
    # Vanlig Drive-fil-ID (bakoverkompatibel)
    return "url", drive_thumbnail_url(text)


def _local_fallback_status(
    secrets: Any,
    *,
    message: str,
    detail: str | None = None,
    drive_connected: bool = False,
) -> StorageStatus:
    return StorageStatus(
        backend="local",
        folder_id=None,
        folder_name=str(LOCAL_MEDIA_DIR),
        durable=False,
        message=message,
        detail=detail,
        backup_ready=False,
        shared_drive_id=resolve_shared_drive_id(secrets),
        drive_connected=drive_connected,
    )


def probe_storage(secrets: Any, user_drive_service=None) -> StorageStatus:
    """Avgjør lager: egen Disk først, deretter Shared Drive, ellers lokalt."""
    oauth_status = probe_oauth_storage(secrets, user_drive_service)
    if oauth_status is not None:
        return oauth_status

    shared_drive_id = resolve_shared_drive_id(secrets)

    # Shared Drive + service account: behold eksisterende app-lager når Disk ikke er koblet.
    if service_account_configured(secrets) and shared_drive_id:
        try:
            service = da.get_drive_service_sa(secrets)
            folder = ensure_app_folder(service, secrets)
            return StorageStatus(
                backend="service_account_drive",
                folder_id=folder["id"],
                folder_name=folder.get("name"),
                durable=True,
                message=(
                    "Google Disk er ikke koblet. Bilder lagres i Shared Drive via "
                    "service account. Koble egen Disk under **Disk** for midlertidig "
                    "lagring på kunstnerens Disk."
                ),
                detail=folder.get("name"),
                backup_ready=False,
                shared_drive_id=shared_drive_id,
                using_shared_drive=True,
                drive_connected=False,
            )
        except Exception as err:
            return _local_fallback_status(
                secrets,
                message=(
                    f"{DRIVE_NOT_CONNECTED_NO} Shared Drive-lager feilet også."
                ),
                detail=str(err),
            )

    if is_streamlit_cloud():
        return _local_fallback_status(
            secrets,
            message=(
                f"{DRIVE_NOT_CONNECTED_NO} "
                "På Streamlit Cloud forsvinner lokale filer ved omstart — koble Disk."
            ),
        )

    return _local_fallback_status(secrets, message=DRIVE_NOT_CONNECTED_NO)


class ImageStore:
    """Kjørende lager for én app-sesjon."""

    def __init__(
        self,
        secrets: Any,
        backup_drive_service=None,
        user_drive_service=None,
    ):
        self.secrets = secrets
        self.user_drive_service = user_drive_service or backup_drive_service
        self.backup_drive_service = backup_drive_service
        self.status = probe_storage(secrets, self.user_drive_service)
        self._sa_service = None
        self._oauth_service = None

        if self.status.backend == "oauth_drive":
            self._oauth_service = self.user_drive_service
            if self._oauth_service is None:
                try:
                    self._oauth_service = da.get_drive_service_oauth(secrets)
                except Exception as err:
                    self.status = _local_fallback_status(
                        secrets,
                        message=(
                            "Kunne ikke starte Google Disk. "
                            "Bilder lagres lokalt som reserve."
                        ),
                        detail=str(err),
                    )
        elif self.status.backend == "service_account_drive":
            try:
                self._sa_service = da.get_drive_service_sa(secrets)
            except Exception as err:
                self.status = _local_fallback_status(
                    secrets,
                    message="Kunne ikke starte app-Drive; faller tilbake til lokalt lager.",
                    detail=str(err),
                )

    @property
    def ready(self) -> bool:
        return self.status.backend in (
            "oauth_drive",
            "service_account_drive",
            "local",
        )

    def _fallback_local_after_quota(self, err: BaseException) -> None:
        shared = resolve_shared_drive_id(self.secrets)
        self.status = StorageStatus(
            backend="local",
            folder_id=None,
            folder_name=str(LOCAL_MEDIA_DIR),
            durable=False,
            message=(
                "Drive-opplasting stoppet (service account uten kvote på Min disk). "
                f"Lagrer lokalt i stedet. {SA_QUOTA_GUIDANCE_NO}"
            ),
            detail=str(err),
            backup_ready=False,
            shared_drive_id=shared,
            using_shared_drive=False,
            drive_connected=self.status.drive_connected,
        )

    def _fallback_local_after_oauth(self, err: BaseException) -> None:
        self.status = _local_fallback_status(
            self.secrets,
            message=(
                "Opplasting til Google Disk feilet. Bildet er lagret lokalt som reserve. "
                "Sjekk Disk-koblingen under fanen **Disk**."
            ),
            detail=str(err),
            drive_connected=True,
        )

    def store(
        self,
        data: bytes,
        filename: str,
        *,
        mimetype: str | None = None,
    ) -> str:
        """Lagre bilde i primærlager. Returnerer Bilde_ID (Drive-id eller local:…)."""
        if not data:
            raise ValueError("Tom bildedata.")

        bilde_id: str
        if self.status.backend == "oauth_drive" and self._oauth_service:
            folder_id = self.status.folder_id
            if not folder_id:
                folder = resolve_user_drive_folder(self.secrets, self._oauth_service)
                if folder:
                    self.status.folder_id = folder["id"]
                    self.status.folder_name = folder.get("name")
                    folder_id = folder["id"]
            if folder_id:
                try:
                    bilde_id = upload_to_drive(
                        self._oauth_service,
                        folder_id,
                        data,
                        filename,
                        mimetype=mimetype,
                        make_public=True,
                        supports_all_drives=True,
                    )
                    try:
                        da.mark_backup_now()
                    except Exception:
                        pass
                except Exception as err:
                    self._fallback_local_after_oauth(err)
                    bilde_id = save_local(data, filename)
            else:
                self.status = _local_fallback_status(
                    self.secrets,
                    message=DRIVE_MISSING_FOLDER_NO,
                    drive_connected=True,
                )
                bilde_id = save_local(data, filename)
        elif self.status.backend == "service_account_drive" and self._sa_service:
            folder_id = self.status.folder_id
            if not folder_id:
                try:
                    folder = ensure_app_folder(self._sa_service, self.secrets)
                    self.status.folder_id = folder["id"]
                    self.status.folder_name = folder.get("name")
                    folder_id = folder["id"]
                except Exception as err:
                    if is_sa_storage_quota_error(err):
                        self._fallback_local_after_quota(err)
                        bilde_id = save_local(data, filename)
                        folder_id = None
                    else:
                        raise
            if folder_id:
                try:
                    bilde_id = upload_to_drive(
                        self._sa_service,
                        folder_id,
                        data,
                        filename,
                        mimetype=mimetype,
                        make_public=True,
                        supports_all_drives=True,
                    )
                except Exception as err:
                    if is_sa_storage_quota_error(err):
                        self._fallback_local_after_quota(err)
                        bilde_id = save_local(data, filename)
                    else:
                        raise
        elif self.status.backend == "local":
            bilde_id = save_local(data, filename)
        else:
            raise RuntimeError(
                "Ingen bildelagring tilgjengelig. "
                "Koble Google Disk under fanen **Disk**, eller kjør lokalt "
                "med skrivetilgang til `.streamlit/media/`.\n\n"
                + DRIVE_NOT_CONNECTED_NO
            )

        # Når egen Disk allerede er primærlager, ikke last opp samme fil to ganger.
        if (
            self.status.backend != "oauth_drive"
            and self.backup_drive_service is not None
        ):
            backup_folder = da.resolve_folder_id(self.secrets)
            if backup_folder:
                try:
                    upload_to_drive(
                        self.backup_drive_service,
                        backup_folder,
                        data,
                        filename,
                        mimetype=mimetype,
                        make_public=False,
                        supports_all_drives=True,
                    )
                    da.mark_backup_now()
                except Exception:
                    # Primærlagring skal ikke feile pga backup
                    pass

        return bilde_id
