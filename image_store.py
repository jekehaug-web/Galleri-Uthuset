"""App-eiet bildelager med valgfri Drive-backup.

Primærlager (varig på Streamlit Cloud): Google Drive via appens
service account (samme credentials som Sheets). Brukerens egen Disk
(OAuth) er valgfri *backup*, ikke krav for import.

Lokal fallback: ``.streamlit/media/`` — fungerer lokalt, men er
**ikke** varig på Streamlit Cloud (ephemeral disk).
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


def is_streamlit_cloud() -> bool:
    """True på Streamlit Community Cloud (ephemeral lokal disk)."""
    if Path("/mount/src").exists():
        return True
    return bool(os.environ.get("STREAMLIT_SHARING_MODE"))


@dataclass
class StorageStatus:
    backend: str  # "service_account_drive" | "local" | "none"
    folder_id: str | None
    folder_name: str | None
    durable: bool
    message: str
    detail: str | None = None
    backup_ready: bool = False
    shared_drive_id: str | None = None
    using_shared_drive: bool = False


SA_QUOTA_GUIDANCE_NO = (
    "Service account har **ingen egen Drive-kvote** på vanlig Min disk. "
    "Johnny må enten:\n"
    "1) Opprette en **Shared Drive**, legge til service account-e-posten "
    "(f.eks. Content manager), og sette `galleri.shared_drive_id` "
    "(evt. `app_storage_folder_id`) i Secrets, **eller**\n"
    "2) Bruke **OAuth / Backup / Disk** så bilder kopieres til Hannes egen Disk "
    "(valgfri backup — ikke primærlager uten Shared Drive).\n"
    "Uten Shared Drive faller appen tilbake til **lokalt lager** "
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


def probe_storage(secrets: Any) -> StorageStatus:
    """Avgjør hvilket lager som kan brukes uten å kreve bruker-OAuth."""
    backup_ready = da.resolve_drive_mode(secrets) == "oauth" and bool(
        da.load_token_dict(secrets)
    )
    shared_drive_id = resolve_shared_drive_id(secrets)

    if service_account_configured(secrets):
        try:
            service = da.get_drive_service_sa(secrets)
            folder = ensure_app_folder(service, secrets)
            using_shared = bool(shared_drive_id)
            if using_shared:
                msg = (
                    "Bilder lagres i Shared Drive via service account. "
                    "Hannes egen Disk er valgfri backup (Backup / Disk)."
                )
            else:
                msg = (
                    "Bilder lagres via service account. "
                    "**Anbefalt:** sett `galleri.shared_drive_id` — SA har ikke kvote på Min disk. "
                    "Hannes egen Disk er valgfri backup."
                )
            return StorageStatus(
                backend="service_account_drive",
                folder_id=folder["id"],
                folder_name=folder.get("name"),
                durable=True,
                message=msg,
                detail=folder.get("name"),
                backup_ready=backup_ready,
                shared_drive_id=shared_drive_id,
                using_shared_drive=using_shared,
            )
        except Exception as err:
            detail = str(err)
            quota = is_sa_storage_quota_error(err)
            if is_streamlit_cloud() and not quota:
                return StorageStatus(
                    backend="none",
                    folder_id=None,
                    folder_name=None,
                    durable=False,
                    message=(
                        "App-lager (service account → Drive) feilet. "
                        "Import er stoppet — lokal disk er ikke varig på Streamlit Cloud. "
                        "Aktiver Drive API, og sett `galleri.shared_drive_id` "
                        "(Shared Drive) + evt. `app_storage_folder_id`."
                    ),
                    detail=detail,
                    backup_ready=backup_ready,
                    shared_drive_id=shared_drive_id,
                )
            # Kvotefeil / lokal kjøring: fall tilbake til lokal disk
            message = (
                f"Drive-opplasting via service account feilet"
                f"{' (SA-kvote / mangler Shared Drive)' if quota else ''}. "
                f"Bruker midlertidig lokalt lager. {SA_QUOTA_GUIDANCE_NO}"
            )
            return StorageStatus(
                backend="local",
                folder_id=None,
                folder_name=str(LOCAL_MEDIA_DIR),
                durable=False,
                message=message,
                detail=detail,
                backup_ready=backup_ready,
                shared_drive_id=shared_drive_id,
            )

    if is_streamlit_cloud():
        return StorageStatus(
            backend="none",
            folder_id=None,
            folder_name=None,
            durable=False,
            message=(
                "Mangler service account i Secrets (`[connections.gsheets]`). "
                "Uten den kan ikke appen lagre bilder varig på Streamlit Cloud. "
                "Hannes egen Disk (OAuth) er valgfri backup — ikke primærlager."
            ),
            backup_ready=backup_ready,
        )

    # Lokal utvikling uten SA
    return StorageStatus(
        backend="local",
        folder_id=None,
        folder_name=str(LOCAL_MEDIA_DIR),
        durable=False,
        message=(
            "Ingen service account i secrets — bilder lagres lokalt under "
            "`.streamlit/media/`. For Streamlit Cloud: sett `[connections.gsheets]`."
        ),
        backup_ready=backup_ready,
    )


class ImageStore:
    """Kjørende lager for én app-sesjon."""

    def __init__(self, secrets: Any, backup_drive_service=None):
        self.secrets = secrets
        self.backup_drive_service = backup_drive_service
        self.status = probe_storage(secrets)
        self._sa_service = None
        if self.status.backend == "service_account_drive":
            try:
                self._sa_service = da.get_drive_service_sa(secrets)
            except Exception as err:
                if is_streamlit_cloud():
                    self.status = StorageStatus(
                        backend="none",
                        folder_id=None,
                        folder_name=None,
                        durable=False,
                        message=(
                            "Kunne ikke starte app-Drive (service account). "
                            "Import er stoppet på Streamlit Cloud."
                        ),
                        detail=str(err),
                        backup_ready=self.status.backup_ready,
                    )
                else:
                    self.status = StorageStatus(
                        backend="local",
                        folder_id=None,
                        folder_name=str(LOCAL_MEDIA_DIR),
                        durable=False,
                        message="Kunne ikke starte app-Drive; faller tilbake til lokalt lager.",
                        detail=str(err),
                        backup_ready=self.status.backup_ready,
                    )

    @property
    def ready(self) -> bool:
        return self.status.backend in ("service_account_drive", "local")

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
            backup_ready=self.status.backup_ready,
            shared_drive_id=shared,
            using_shared_drive=False,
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
        if self.status.backend == "service_account_drive" and self._sa_service:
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
                "Sett `galleri.shared_drive_id` (Shared Drive) + `[connections.gsheets]`, "
                "eller kjør lokalt med skrivetilgang til `.streamlit/media/`.\n\n"
                + SA_QUOTA_GUIDANCE_NO
            )

        # Valgfri backup til brukerens egen Disk
        if self.backup_drive_service is not None:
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
