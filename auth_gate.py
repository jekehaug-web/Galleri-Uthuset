"""Pålogging: passord (bcrypt, per bruker) og/eller Google (Streamlit OIDC).

Roller (admin, kunstner) og artist_id kommer fra [[galleri.users]] i secrets.
Besøkende er ikke innlogget. Klartekstpassord godtas ikke.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

import drive_auth as da
import galleri_access as access


SESSION_AUTH_KEY = "galleri_authenticated"
SESSION_METHOD_KEY = "galleri_auth_method"
SESSION_LABEL_KEY = "galleri_auth_label"
SESSION_EMAIL_KEY = "galleri_auth_email"
SESSION_ROLE_KEY = "galleri_auth_role"


def _safe_get(secrets: Any, *keys: str, default: Any = None) -> Any:
    return da._safe_secrets_get(secrets, *keys, default=default)


def password_configured(secrets: Any) -> bool:
    return access.password_method_configured(access.load_directory(secrets))


def google_auth_configured(secrets: Any) -> bool:
    """True når Streamlit [auth] har det som trengs for st.login()."""
    client_id = _safe_get(secrets, "auth", "client_id")
    client_secret = _safe_get(secrets, "auth", "client_secret")
    cookie = _safe_get(secrets, "auth", "cookie_secret")
    meta = _safe_get(secrets, "auth", "server_metadata_url")
    # Navngitt provider [auth.google]
    if not client_id:
        client_id = _safe_get(secrets, "auth", "google", "client_id")
        client_secret = _safe_get(secrets, "auth", "google", "client_secret")
        meta = meta or _safe_get(secrets, "auth", "google", "server_metadata_url")
    redirect = _safe_get(secrets, "auth", "redirect_uri")
    return bool(client_id and client_secret and cookie and redirect and meta)


def auth_required(secrets: Any) -> bool:
    """Om minst én innloggingsmetode er konfigurert og ikke skrudd av.

    ``require = false`` skjuler ikke redigering. Kunstnerportalen krever
    likevel en innlogget administrator eller kunstner.
    """
    explicit = _safe_get(secrets, "galleri", "auth", "require")
    if explicit is False or explicit == "false":
        return False
    return password_configured(secrets) or google_auth_configured(secrets)


def _google_email() -> str | None:
    try:
        user = st.user
        if not getattr(user, "is_logged_in", False):
            return None
    except Exception:
        return None
    email = (getattr(user, "email", None) or "").strip().lower()
    return email or None


def _persist(user: access.User, method: str) -> None:
    st.session_state[SESSION_AUTH_KEY] = True
    st.session_state[SESSION_METHOD_KEY] = method
    st.session_state[SESSION_EMAIL_KEY] = user.email
    st.session_state[SESSION_LABEL_KEY] = user.navn or user.email
    st.session_state[SESSION_ROLE_KEY] = user.role


def _clear_session() -> None:
    for key in (
        SESSION_AUTH_KEY,
        SESSION_METHOD_KEY,
        SESSION_LABEL_KEY,
        SESSION_EMAIL_KEY,
        SESSION_ROLE_KEY,
    ):
        st.session_state.pop(key, None)


def current_user(secrets: Any) -> access.User | None:
    """Innlogget administrator eller kunstner, ellers None."""
    directory = access.load_directory(secrets)
    if (
        st.session_state.get(SESSION_METHOD_KEY) == "password"
        and st.session_state.get(SESSION_AUTH_KEY)
    ):
        email = st.session_state.get(SESSION_EMAIL_KEY) or ""
        result = access.authorize_email(directory, str(email))
        if result.user is not None:
            _persist(result.user, "password")
            return result.user
        _clear_session()

    google_email = _google_email()
    if google_email:
        result = access.authorize_email(directory, google_email)
        if result.user is not None:
            _persist(result.user, "google")
            return result.user
        return None
    return None


def logout() -> None:
    _clear_session()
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
    role = access.role_label(str(st.session_state.get(SESSION_ROLE_KEY) or ""))
    via = "Google" if method == "google" else "passord" if method == "password" else method
    cols = st.columns([6, 2, 1])
    with cols[0]:
        st.caption(f"Innlogget som {label} · {role} · {via}")
    with cols[2]:
        if st.button("Logg ut", use_container_width=True):
            logout()


def render_auth_setup_banner(secrets: Any) -> None:
    """Synlig melding når pålogging ikke er aktiv."""
    explicit = _safe_get(secrets, "galleri", "auth", "require")
    disabled = explicit is False or explicit == "false"
    with st.expander(
        "Pålogging er av" if disabled else "Pålogging er ikke satt opp",
        expanded=True,
    ):
        if disabled:
            st.info(
                "`[galleri.auth] require = false` er satt. "
                "Det åpner ikke registrering. Fjern flagget og legg inn brukere for å logge inn."
            )
        else:
            st.warning(
                "Ingen innloggingsmetode er konfigurert, så registrering og redigering er stengt."
            )
        st.markdown(
            """
Legg inn brukere i Streamlit Secrets. Passord lagres som **bcrypt-hash**, aldri i klartekst.

```bash
python scripts/hash_password.py
```

```toml
[galleri.auth]
allowed_emails = ["jensenham@gmail.com", "johnny@example.com"]

[[galleri.users]]
email = "jensenham@gmail.com"
rolle = "kunstner"
artist_id = "hanne"
navn = "Hanne"
password_hash = "LIM-INN-BCRYPT-HASH"
```

Google krever i tillegg `[auth]` med `client_id`, `client_secret`, `cookie_secret`,
`redirect_uri` (må ende med `/oauth2callback`) og `server_metadata_url`.

Se `.streamlit/secrets-paalogging.eksempel.toml` og README.
            """
        )


def render_login_gate(secrets: Any) -> bool:
    """
    Vis påloggingsskjerm. Returnerer True når en administrator eller kunstner
    er innlogget. Besøkende slipper ikke inn i kunstnerportalen.
    """
    user = current_user(secrets)
    if access.can_access_workspace(user):
        return True

    directory = access.load_directory(secrets)
    google_email = _google_email()
    if google_email:
        denied = access.authorize_email(directory, google_email)
        if denied.user is None:
            st.error(access.denial_message(denied, email=google_email, google=True))
            if st.button("Logg ut av Google"):
                logout()

    has_pwd = access.password_method_configured(directory)
    has_google = google_auth_configured(secrets)

    st.subheader("Logg inn")
    if not has_pwd and not has_google:
        render_auth_setup_banner(secrets)
        st.stop()

    if has_pwd and has_google:
        st.write(
            "Logg inn med e-post og passord, eller med Google, "
            "for å registrere og redigere verk."
        )
    elif has_google:
        st.write("Logg inn med Google for å registrere og redigere verk.")
    else:
        st.write("Logg inn med e-post og passord for å registrere og redigere verk.")

    require_flag = _safe_get(secrets, "galleri", "auth", "require")
    if require_flag is False or require_flag == "false":
        st.caption(
            "`require = false` skrur ikke av rollekontrollen. "
            "Du må fortsatt logge inn for å registrere verk."
        )

    if has_pwd:
        with st.form("passord_login"):
            email = st.text_input("E-post")
            pwd = st.text_input("Passord", type="password")
            submitted = st.form_submit_button("Logg inn med passord", type="primary")
            if submitted:
                if not str(email).strip() or not pwd:
                    st.error("Skriv inn e-post og passord.")
                else:
                    result = access.authenticate_password(directory, email, pwd)
                    if result.user is not None:
                        _persist(result.user, "password")
                        st.rerun()
                    else:
                        st.error(access.denial_message(result))

    if has_pwd and has_google:
        st.markdown("---")
        st.caption("eller")

    if has_google:
        st.write("Logg inn med Google-kontoen din.")
        provider = None
        if _safe_get(secrets, "auth", "google", "client_id"):
            provider = "google"
        try:
            if provider:
                st.button(
                    "Logg inn med Google",
                    on_click=st.login,
                    kwargs={"provider": provider},
                    type="primary" if not has_pwd else "secondary",
                )
            else:
                st.button(
                    "Logg inn med Google",
                    on_click=st.login,
                    type="primary" if not has_pwd else "secondary",
                )
        except Exception as err:
            st.error(f"Google-innlogging er ikke klar: {err}")
            st.caption(
                "Installer `Authlib` (`pip install 'streamlit[auth]'`) og sjekk `[auth]` i secrets."
            )

    st.stop()
    return False
