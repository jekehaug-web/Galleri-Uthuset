"""Pålogging for Hanne-fasen: passord og/eller Google (Streamlit OIDC)."""

from __future__ import annotations

import hashlib
import hmac
from typing import Any

import streamlit as st

import drive_auth as da
import ui_theme


SESSION_AUTH_KEY = "galleri_authenticated"
SESSION_METHOD_KEY = "galleri_auth_method"
SESSION_LABEL_KEY = "galleri_auth_label"

GOOGLE_OIDC_METADATA_URL = da.GOOGLE_OIDC_METADATA_URL


def _safe_get(secrets: Any, *keys: str, default: Any = None) -> Any:
    return da._safe_secrets_get(secrets, *keys, default=default)


def _plain_mapping(value: Any) -> Any:
    if hasattr(value, "to_dict"):
        try:
            value = value.to_dict()
        except Exception:
            pass
    if isinstance(value, dict):
        return {str(k): _plain_mapping(v) for k, v in value.items()}
    return value


def password_configured(secrets: Any) -> bool:
    pwd = _safe_get(secrets, "galleri", "auth", "password")
    pwd_hash = _safe_get(secrets, "galleri", "auth", "password_hash")
    return bool(pwd) or bool(pwd_hash)


def _google_client_fields(secrets: Any) -> dict[str, Any]:
    client_id = _safe_get(secrets, "auth", "client_id")
    client_secret = _safe_get(secrets, "auth", "client_secret")
    named = False
    if not client_id:
        client_id = _safe_get(secrets, "auth", "google", "client_id")
        client_secret = _safe_get(secrets, "auth", "google", "client_secret")
        named = bool(client_id)
    cookie = _safe_get(secrets, "auth", "cookie_secret")
    redirect = _safe_get(secrets, "auth", "redirect_uri")
    meta = _safe_get(secrets, "auth", "server_metadata_url")
    if not meta:
        meta = _safe_get(secrets, "auth", "google", "server_metadata_url")
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "cookie_secret": cookie,
        "redirect_uri": redirect,
        "server_metadata_url": meta,
        "named_google": named,
    }


def google_server_metadata_url(secrets: Any) -> str | None:
    fields = _google_client_fields(secrets)
    meta = fields.get("server_metadata_url")
    if meta:
        return str(meta).strip()
    if fields.get("client_id"):
        return GOOGLE_OIDC_METADATA_URL
    return None


def google_redirect_uri_ok(redirect: Any) -> bool:
    if not redirect:
        return False
    text = str(redirect).strip().rstrip("/")
    return text.endswith("/oauth2callback")


def google_auth_attempted(secrets: Any) -> bool:
    """True når Johnny har begynt å sette opp [auth], selv om noe mangler."""
    fields = _google_client_fields(secrets)
    return any(
        fields.get(key)
        for key in (
            "client_id",
            "client_secret",
            "cookie_secret",
            "redirect_uri",
            "server_metadata_url",
        )
    ) or bool(_safe_get(secrets, "auth", "google", "client_id"))


def google_auth_missing_fields(secrets: Any) -> list[str]:
    fields = _google_client_fields(secrets)
    missing: list[str] = []
    if not fields.get("client_id"):
        missing.append("client_id")
    if not fields.get("client_secret"):
        missing.append("client_secret")
    if not fields.get("cookie_secret"):
        missing.append("cookie_secret")
    if not fields.get("redirect_uri"):
        missing.append("redirect_uri")
    elif not google_redirect_uri_ok(fields.get("redirect_uri")):
        missing.append("redirect_uri (må ende med /oauth2callback)")
    return missing


def google_auth_configured(secrets: Any) -> bool:
    """True når Streamlit [auth] har det som trengs for st.login()."""
    if not google_auth_attempted(secrets):
        return False
    return not google_auth_missing_fields(secrets)


def google_auth_setup_error(secrets: Any) -> str | None:
    """Norsk forklaring når Google ser ut til å være påbegynt, men ikke klar."""
    if not google_auth_attempted(secrets):
        return None
    missing = google_auth_missing_fields(secrets)
    if not missing:
        redirect = _google_client_fields(secrets).get("redirect_uri")
        if redirect and not google_redirect_uri_ok(redirect):
            return (
                "Google-pålogging er påbegynt, men `redirect_uri` under `[auth]` "
                "må ende med `/oauth2callback` (ikke app-roten som Disk bruker)."
            )
        return None
    listed = ", ".join(f"`{item}`" for item in missing)
    return (
        "Google-pålogging er påbegynt i secrets, men knappen kan ikke vises ennå. "
        f"Mangler: {listed}. "
        "`server_metadata_url` kan utelates — appen bruker Googles faste adresse. "
        "Disk-nøkler under `[galleri.oauth]` slår ikke på app-innlogging."
    )


def google_login_provider(secrets: Any) -> str | None:
    if _safe_get(secrets, "auth", "google", "client_id"):
        return "google"
    return None


def ensure_google_oidc_defaults() -> None:
    """
    Streamlit krever server_metadata_url ved st.login.
    Hvis [auth] ellers er satt for Google, fyll inn Googles faste URL i minnet.
    """
    try:
        from streamlit.runtime.secrets import secrets_singleton
    except Exception:
        return
    try:
        if not secrets_singleton.load_if_toml_exists():
            return
        auth_section = secrets_singleton.get("auth")
    except Exception:
        return
    if not auth_section:
        return
    auth_plain = _plain_mapping(auth_section)
    if not isinstance(auth_plain, dict):
        return
    changed = False
    has_default_client = bool(auth_plain.get("client_id") and auth_plain.get("client_secret"))
    if has_default_client and not auth_plain.get("server_metadata_url"):
        auth_plain["server_metadata_url"] = GOOGLE_OIDC_METADATA_URL
        changed = True
    google_section = auth_plain.get("google")
    if isinstance(google_section, dict):
        if (
            google_section.get("client_id")
            and google_section.get("client_secret")
            and not google_section.get("server_metadata_url")
        ):
            google_section["server_metadata_url"] = GOOGLE_OIDC_METADATA_URL
            auth_plain["google"] = google_section
            changed = True
    if not changed:
        return
    try:
        secrets_singleton.merge_programmatic_secrets({"auth": auth_plain})
    except Exception:
        pass


def auth_required(secrets: Any) -> bool:
    """Krev innlogging når minst én metode er konfigurert."""
    explicit = _safe_get(secrets, "galleri", "auth", "require")
    if explicit is False or explicit == "false":
        return False
    return password_configured(secrets) or google_auth_configured(secrets)


def _verify_password(secrets: Any, candidate: str) -> bool:
    expected = _safe_get(secrets, "galleri", "auth", "password")
    expected_hash = _safe_get(secrets, "galleri", "auth", "password_hash")
    if expected_hash:
        digest = hashlib.sha256(candidate.encode("utf-8")).hexdigest()
        return hmac.compare_digest(digest, str(expected_hash).strip().lower())
    if expected is None:
        return False
    return hmac.compare_digest(candidate, str(expected))


def _allowed_google_emails(secrets: Any) -> list[str]:
    raw = _safe_get(secrets, "galleri", "auth", "allowed_emails", default=None)
    if raw is None:
        return []
    if isinstance(raw, str):
        return [e.strip().lower() for e in raw.split(",") if e.strip()]
    try:
        return [str(e).strip().lower() for e in raw if str(e).strip()]
    except TypeError:
        return []


def _google_user_ok(secrets: Any) -> tuple[bool, str | None]:
    """Sjekk st.user etter Google-innlogging. Returnerer (ok, visningsnavn)."""
    try:
        user = st.user
        if not getattr(user, "is_logged_in", False):
            return False, None
    except Exception:
        return False, None

    email = (getattr(user, "email", None) or "").strip().lower()
    name = getattr(user, "name", None) or email or "Google-bruker"
    allowed = _allowed_google_emails(secrets)
    if allowed and email not in allowed:
        return False, None
    return True, str(name)


def is_authenticated(secrets: Any) -> bool:
    if st.session_state.get(SESSION_AUTH_KEY):
        return True
    ok, label = _google_user_ok(secrets)
    if ok:
        st.session_state[SESSION_AUTH_KEY] = True
        st.session_state[SESSION_METHOD_KEY] = "google"
        st.session_state[SESSION_LABEL_KEY] = label
        return True
    return False


def logout() -> None:
    st.session_state.pop(SESSION_AUTH_KEY, None)
    st.session_state.pop(SESSION_METHOD_KEY, None)
    st.session_state.pop(SESSION_LABEL_KEY, None)
    try:
        if getattr(st.user, "is_logged_in", False):
            st.logout()
            return
    except Exception:
        pass
    st.rerun()


def render_user_chip() -> None:
    method = st.session_state.get(SESSION_METHOD_KEY) or ""
    if method in ("åpen", ""):
        return
    label = st.session_state.get(SESSION_LABEL_KEY) or "Innlogget"
    cols = st.columns([6, 2, 1])
    with cols[0]:
        if method == "google":
            st.caption(f"Innlogget med Google · {label}")
        elif method == "password":
            st.caption("Innlogget med passord")
        else:
            st.caption(f"Innlogget · {label}")
    with cols[2]:
        if st.button("Logg ut", use_container_width=True):
            logout()


def render_google_setup_error(secrets: Any) -> None:
    message = google_auth_setup_error(secrets)
    if message:
        st.error(message)


def render_auth_setup_banner(secrets: Any) -> None:
    """Synlig melding når pålogging ikke er aktiv (ikke blank/«ødelagt»)."""
    render_google_setup_error(secrets)
    if auth_required(secrets):
        return
    explicit = _safe_get(secrets, "galleri", "auth", "require")
    disabled = explicit is False or explicit == "false"
    with st.expander(
        "Teknisk: pålogging er ikke aktiv" if not disabled else "Teknisk: pålogging er slått av",
        expanded=False,
    ):
        if disabled:
            st.caption(
                "Appen er åpen uten login (`require = false`). "
                "Johnny kan slå på passord eller Google-auth i secrets når det trengs."
            )
        else:
            st.caption(
                "Ingen innloggingsmetode er satt i secrets ennå — appen er åpen uten login-skjerm."
            )
        st.markdown(
            """
For **Logg inn**-skjerm, legg til passord og/eller Google i Cloud Secrets:

```toml
[galleri.auth]
password = "et-sterkt-passord"
```

Google-pålogging krever en egen `[auth]`-blokk (Streamlit OIDC).
Drive-backup bruker `[galleri.oauth]`.
Se **DEPLOY-STREAMLIT.md**.
            """
        )


def render_login_gate(secrets: Any) -> bool:
    """
    Vis påloggingsskjerm. Returnerer True hvis brukeren er autentisert
    (eller auth ikke er påkrevd).
    """
    if not auth_required(secrets):
        st.session_state.setdefault(SESSION_AUTH_KEY, True)
        st.session_state.setdefault(SESSION_METHOD_KEY, "åpen")
        st.session_state.setdefault(SESSION_LABEL_KEY, "uten pålogging")
        # Banner vises i app.py etter tittel — ikke blank login-tilstand
        return True

    if is_authenticated(secrets):
        return True

    # Google kan ha feilet pga e-postfilter
    try:
        if getattr(st.user, "is_logged_in", False):
            allowed = _allowed_google_emails(secrets)
            email = (getattr(st.user, "email", None) or "").strip().lower()
            if allowed and email not in allowed:
                st.error(
                    f"Kontoen «{email}» har ikke tilgang. "
                    "Be Johnny legge e-posten til i allowed_emails."
                )
                if st.button("Prøv en annen Google-konto"):
                    st.logout()
                st.stop()
    except Exception:
        pass

    has_pwd = password_configured(secrets)
    has_google = google_auth_configured(secrets)
    google_error = google_auth_setup_error(secrets)

    if has_pwd and has_google:
        lede = "Dette er ditt private bildearkiv. Logg inn med passord eller med Google-konto."
    elif has_google:
        lede = "Dette er ditt private bildearkiv. Logg inn med Google-kontoen din."
    else:
        lede = "Dette er ditt private bildearkiv. Logg inn med passordet til arkivet."

    ui_theme.render_brand_hero(lede=lede)
    st.markdown('<div class="gu-section-label">Logg inn</div>', unsafe_allow_html=True)

    if google_error:
        st.error(google_error)

    if not has_pwd and not has_google:
        st.warning("Pålogging er markert som påkrevd, men ingen metode er konfigurert.")
        st.info(
            "Sett `[galleri.auth] password` og/eller Streamlit `[auth]` "
            "(Google) i secrets. Drive-backup bruker `[galleri.oauth]`. "
            "Se DEPLOY-STREAMLIT.md."
        )
        st.stop()

    if has_pwd:
        with st.form("passord_login"):
            pwd = st.text_input("Passord", type="password")
            submitted = st.form_submit_button(
                "Logg inn med passord",
                type="primary",
                use_container_width=True,
            )
            if submitted:
                if _verify_password(secrets, pwd):
                    st.session_state[SESSION_AUTH_KEY] = True
                    st.session_state[SESSION_METHOD_KEY] = "password"
                    st.session_state[SESSION_LABEL_KEY] = "passord"
                    st.rerun()
                else:
                    st.error("Feil passord.")

    if has_pwd and has_google:
        st.markdown(
            '<p class="gu-login-or">eller</p>',
            unsafe_allow_html=True,
        )

    if has_google:
        st.write("Fortsett med Google-kontoen som hører til arkivet.")
        ensure_google_oidc_defaults()
        provider = google_login_provider(secrets)
        google_kwargs: dict[str, Any] = {
            "type": "primary" if not has_pwd else "secondary",
            "use_container_width": True,
        }
        try:
            if provider:
                st.button(
                    "Logg inn med Google",
                    on_click=st.login,
                    kwargs={"provider": provider},
                    **google_kwargs,
                )
            else:
                st.button(
                    "Logg inn med Google",
                    on_click=st.login,
                    **google_kwargs,
                )
        except Exception as err:
            st.error(f"Google-innlogging er ikke klar: {err}")
            st.caption("Installer `Authlib` (`pip install 'streamlit[auth]'`) og sjekk `[auth]` i secrets.")

    st.stop()
    return False
