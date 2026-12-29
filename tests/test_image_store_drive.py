"""Midlertidig Disk-lager: lokal reserve uten Drive-hemmeligheter."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import image_store


class _EmptySecrets(dict):
    def __getitem__(self, key):
        raise KeyError(key)


def test_probe_without_drive_falls_back_to_local():
    status = image_store.probe_storage(_EmptySecrets())
    assert status.backend == "local"
    assert status.durable is False
    assert status.drive_connected is False
    assert "ikke koblet" in status.message.lower() or "Disk" in status.message


def test_store_without_drive_writes_local_file(tmp_path, monkeypatch):
    monkeypatch.setattr(image_store, "LOCAL_MEDIA_DIR", tmp_path)
    store = image_store.ImageStore(_EmptySecrets())
    assert store.ready
    bilde_id = store.store(b"fake-image-bytes", "verk.jpg", mimetype="image/jpeg")
    assert image_store.is_local_ref(bilde_id)
    path = image_store.local_path_for(bilde_id)
    assert path is not None
    # local_path_for uses module LOCAL_MEDIA_DIR
    assert Path(path).is_file()
    assert Path(path).read_bytes() == b"fake-image-bytes"


def test_oauth_store_uploads_to_user_drive_folder(monkeypatch):
    secrets = _EmptySecrets()
    fake_service = MagicMock()
    monkeypatch.setattr(image_store, "oauth_drive_ready", lambda _s: True)
    monkeypatch.setattr(
        image_store,
        "resolve_user_drive_folder",
        lambda _s, _svc=None: {"id": "folder123", "name": "Galleri_Uthuset_Bilder"},
    )
    monkeypatch.setattr(
        image_store.da,
        "get_drive_service_oauth",
        lambda _s: fake_service,
    )
    monkeypatch.setattr(image_store.da, "resolve_drive_mode", lambda _s: "oauth")
    monkeypatch.setattr(image_store.da, "load_token_dict", lambda _s=None: {"refresh_token": "x"})
    monkeypatch.setattr(image_store.da, "mark_backup_now", lambda: "now")

    uploaded = {}

    def _fake_upload(service, folder_id, data, filename, **kwargs):
        uploaded["folder_id"] = folder_id
        uploaded["data"] = data
        uploaded["filename"] = filename
        uploaded["make_public"] = kwargs.get("make_public")
        return "drive-file-1"

    monkeypatch.setattr(image_store, "upload_to_drive", _fake_upload)

    store = image_store.ImageStore(secrets, user_drive_service=fake_service)
    assert store.status.backend == "oauth_drive"
    assert store.status.folder_id == "folder123"
    bilde_id = store.store(b"png-bytes", "verk.png", mimetype="image/png")
    assert bilde_id == "drive-file-1"
    assert uploaded["folder_id"] == "folder123"
    assert uploaded["data"] == b"png-bytes"


def test_oauth_upload_failure_keeps_local_reserve(tmp_path, monkeypatch):
    monkeypatch.setattr(image_store, "LOCAL_MEDIA_DIR", tmp_path)
    fake_service = MagicMock()
    monkeypatch.setattr(image_store, "oauth_drive_ready", lambda _s: True)
    monkeypatch.setattr(
        image_store,
        "resolve_user_drive_folder",
        lambda _s, _svc=None: {"id": "folder123", "name": "Galleri_Uthuset_Bilder"},
    )
    monkeypatch.setattr(image_store.da, "resolve_drive_mode", lambda _s: "oauth")
    monkeypatch.setattr(image_store.da, "load_token_dict", lambda _s=None: {"refresh_token": "x"})

    def _boom(*_a, **_k):
        raise RuntimeError("Drive nede")

    monkeypatch.setattr(image_store, "upload_to_drive", _boom)
    store = image_store.ImageStore(_EmptySecrets(), user_drive_service=fake_service)
    bilde_id = store.store(b"abc", "verk.jpg")
    assert image_store.is_local_ref(bilde_id)
    assert store.status.backend == "local"


def test_known_bilder_folder_id_matches_existing_archive():
    assert image_store.KNOWN_BILDER_FOLDER_ID == "1jeRkZ9vFOAJs3CtJkdXM3J9hlwQtxudJ"
    assert image_store.KNOWN_BILDER_FOLDER_NAME == "Galleri_Uthuset_Bilder"
