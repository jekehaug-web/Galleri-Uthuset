"""Konfig-sjekk, redirect-normalisering og Disk-callback uten ekte Google."""

from __future__ import annotations

from types import SimpleNamespace

import drive_auth as da
import auth_gate


GOOGLE_META = "https://accounts.google.com/.well-known/openid-configuration"


def _auth_complete(**extra):
    data = {
        "client_id": "login-id.apps.googleusercontent.com",
        "client_secret": "login-secret",
        "cookie_secret": "cookie",
        "redirect_uri": "http://localhost:8501/oauth2callback",
        "server_metadata_url": GOOGLE_META,
    }
    data.update(extra)
    return {"auth": data}


def test_google_login_ready_without_metadata_url():
    secrets = _auth_complete()
    del secrets["auth"]["server_metadata_url"]
    assert auth_gate.google_auth_configured(secrets) is True
    assert auth_gate.google_server_metadata_url(secrets) == GOOGLE_META
    assert auth_gate.google_auth_setup_error(secrets) is None


def test_google_login_named_provider_without_metadata():
    secrets = {
        "auth": {
            "cookie_secret": "cookie",
            "redirect_uri": "https://app.streamlit.app/oauth2callback",
            "google": {
                "client_id": "id.apps.googleusercontent.com",
                "client_secret": "secret",
            },
        }
    }
    assert auth_gate.google_auth_configured(secrets) is True
    assert auth_gate.google_login_provider(secrets) == "google"


def test_incomplete_google_does_not_enable_login_but_explains():
    secrets = {
        "auth": {
            "client_id": "id.apps.googleusercontent.com",
            "client_secret": "secret",
        }
    }
    assert auth_gate.google_auth_configured(secrets) is False
    assert auth_gate.auth_required(secrets) is False
    error = auth_gate.google_auth_setup_error(secrets)
    assert error is not None
    assert "cookie_secret" in error
    assert "redirect_uri" in error


def test_google_login_rejects_drive_root_redirect():
    secrets = _auth_complete(redirect_uri="http://localhost:8501/")
    assert auth_gate.google_auth_configured(secrets) is False
    error = auth_gate.google_auth_setup_error(secrets)
    assert error is not None
    assert "oauth2callback" in error


def test_drive_oauth_keys_do_not_enable_app_google_login():
    secrets = {
        "galleri": {
            "oauth": {
                "client_id": "drive-id.apps.googleusercontent.com",
                "client_secret": "drive-secret",
                "redirect_uri": "http://localhost:8501/",
            }
        }
    }
    assert auth_gate.google_auth_configured(secrets) is False
    assert auth_gate.auth_required(secrets) is False
    assert da.oauth_client_from_secrets(secrets)["client_id"].startswith("drive-id")


def test_disk_can_reuse_auth_client_but_not_login_redirect():
    secrets = _auth_complete()
    client = da.oauth_client_from_secrets(secrets)
    assert client is not None
    assert client["client_id"] == secrets["auth"]["client_id"]
    redirect = da.resolve_drive_redirect_uri(secrets)
    assert redirect == "http://localhost:8501/"
    assert not redirect.endswith("/oauth2callback")


def test_normalize_drive_redirect_adds_slash_and_rejects_login_callback():
    assert da.normalize_drive_redirect_uri("http://localhost:8501") == "http://localhost:8501/"
    assert (
        da.normalize_drive_redirect_uri("https://galleri.streamlit.app")
        == "https://galleri.streamlit.app/"
    )
    try:
        da.normalize_drive_redirect_uri("http://localhost:8501/oauth2callback")
        raise AssertionError("skulle avvist /oauth2callback")
    except ValueError as err:
        assert "oauth2callback" in str(err)


def test_drive_redirect_derived_from_auth_callback():
    derived = da.drive_redirect_from_auth_redirect(
        "https://galleri-uthuset.streamlit.app/oauth2callback"
    )
    assert derived == "https://galleri-uthuset.streamlit.app/"


def test_state_roundtrip_keeps_redirect_uri():
    state = da.encode_drive_oauth_state("nonce123", "https://example.streamlit.app/")
    decoded = da.decode_drive_oauth_state(state)
    assert decoded is not None
    assert decoded["nonce"] == "nonce123"
    assert decoded["redirect_uri"] == "https://example.streamlit.app/"
    assert da.decode_drive_oauth_state("streamlit-oidc-state") is None


def test_callback_detection_ignores_streamlit_login_path(tmp_path, monkeypatch):
    monkeypatch.setattr(da, "PENDING_OAUTH_PATH", tmp_path / "drive_oauth_pending.json")
    state = da.encode_drive_oauth_state("n", "http://localhost:8501/")
    query = {"code": "abc", "state": state}
    assert da.is_drive_oauth_callback(query, path="/") is True
    assert da.is_drive_oauth_callback(query, path="/oauth2callback") is False
    assert da.is_drive_oauth_callback({"code": "abc"}, path="/") is False


def test_callback_uses_state_redirect_when_session_is_gone(tmp_path, monkeypatch):
    monkeypatch.setattr(da, "STREAMLIT_DIR", tmp_path)
    monkeypatch.setattr(da, "TOKEN_PATH", tmp_path / "drive_token.json")
    monkeypatch.setattr(da, "LOCAL_CONFIG_PATH", tmp_path / "galleri_local.toml")
    monkeypatch.setattr(da, "PENDING_OAUTH_PATH", tmp_path / "drive_oauth_pending.json")

    secrets = {
        "galleri": {
            "oauth": {
                "client_id": "id.apps.googleusercontent.com",
                "client_secret": "secret",
                "redirect_uri": "http://localhost:8501/",
            }
        }
    }
    redirect = "https://live.streamlit.app/"
    state = da.encode_drive_oauth_state("n1", redirect)
    da.save_pending_oauth(
        {
            "state": state,
            "nonce": "n1",
            "redirect_uri": redirect,
            "code_verifier": "verifier-value-abcdefghijklmnopqrstuvwxyz012345",
        }
    )

    captured: dict[str, str] = {}

    def fake_exchange(flow, code, verifier):
        captured["code"] = code
        captured["verifier"] = verifier
        captured["redirect"] = flow.redirect_uri
        return SimpleNamespace(
            token="access",
            refresh_token="refresh",
            scopes=da.DRIVE_SCOPES,
            expiry=None,
        )

    result = da.complete_drive_oauth_callback(
        secrets=secrets,
        query={"code": "auth-code", "state": state},
        path="/",
        session_redirect=None,
        local_redirect=None,
        exchange_fn=fake_exchange,
        fetch_email_fn=lambda: "hanne@example.com",
    )
    assert result["handled"] is True
    assert result["ok"] is True
    assert result["email"] == "hanne@example.com"
    assert captured["redirect"] == redirect
    assert captured["verifier"].startswith("verifier-value")
    saved = da.load_token_dict(secrets)
    assert saved is not None
    assert saved["refresh_token"] == "refresh"
    assert da.load_pending_oauth() is None


def test_callback_missing_refresh_token_is_norwegian_error(tmp_path, monkeypatch):
    monkeypatch.setattr(da, "STREAMLIT_DIR", tmp_path)
    monkeypatch.setattr(da, "TOKEN_PATH", tmp_path / "drive_token.json")
    monkeypatch.setattr(da, "LOCAL_CONFIG_PATH", tmp_path / "galleri_local.toml")
    monkeypatch.setattr(da, "PENDING_OAUTH_PATH", tmp_path / "drive_oauth_pending.json")

    secrets = {
        "auth": {
            "client_id": "id.apps.googleusercontent.com",
            "client_secret": "secret",
            "cookie_secret": "cookie",
            "redirect_uri": "http://localhost:8501/oauth2callback",
        }
    }
    redirect = "http://localhost:8501/"
    state = da.encode_drive_oauth_state("n2", redirect)
    da.save_pending_oauth(
        {
            "state": state,
            "redirect_uri": redirect,
            "code_verifier": "verifier-value-abcdefghijklmnopqrstuvwxyz012345",
        }
    )

    def fake_exchange(flow, code, verifier):
        return SimpleNamespace(
            token="access",
            refresh_token=None,
            scopes=da.DRIVE_SCOPES,
            expiry=None,
        )

    result = da.complete_drive_oauth_callback(
        secrets=secrets,
        query={"code": "auth-code", "state": state},
        exchange_fn=fake_exchange,
        fetch_email_fn=lambda: None,
    )
    assert result["handled"] is True
    assert result["ok"] is False
    assert result["refresh_token_missing"] is True
    assert "refresh_token" in (result["error"] or "")


def test_callback_without_pending_verifier_asks_to_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(da, "STREAMLIT_DIR", tmp_path)
    monkeypatch.setattr(da, "PENDING_OAUTH_PATH", tmp_path / "drive_oauth_pending.json")
    secrets = {
        "galleri": {
            "oauth": {
                "client_id": "id.apps.googleusercontent.com",
                "client_secret": "secret",
            }
        }
    }
    state = da.encode_drive_oauth_state("n3", "http://localhost:8501/")
    result = da.complete_drive_oauth_callback(
        secrets=secrets,
        query={"code": "auth-code", "state": state},
    )
    assert result["handled"] is True
    assert result["ok"] is False
    assert "Start innlogging på nytt" in (result["error"] or "")


def test_query_value_accepts_list():
    assert da.query_value({"code": ["xyz"]}, "code") == "xyz"
    assert da.query_value({"code": "xyz"}, "code") == "xyz"


def test_norwegian_oauth_error_invalid_client():
    msg = da.norwegian_oauth_error("(invalid_client) The OAuth client was not found.")
    assert "OAuth-klienten" in msg
    assert "invalid_client" not in msg
