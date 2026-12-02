"""Pålogging for Hanne-fasen: passord og/eller Google (Streamlit OIDC)."""

from __future__ import annotations

import hashlib
import hmac
from typing import Any

import streamlit as st

import drive_auth as da


SESSION_AUTH_KEY = "galleri_authenticated"
SESSION_METHOD_KEY = "galleri_auth_method"
SESSION_LABEL_KEY = "galleri_auth_label"


def _safe_get(secrets: Any, *keys: str, default: Any = None) -> Any:
    return da._safe_secrets_get(secrets, *keys, default=default)


def password_configured(secrets: Any) -> bool:
    pwd = _safe_get(secrets, "galleri", "auth", "password")
    pwd_hash = _safe_get(secrets, "galleri", "auth", "password_hash")
    return bool(pwd) or bool(pwd_hash)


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


def render_auth_setup_banner(secrets: Any) -> None:
    """Synlig melding når pålogging ikke er aktiv (ikke blank/«ødelagt»)."""
    if auth_required(secrets):
        return
    explicit = _safe_get(secrets, "galleri", "auth", "require")
    disabled = explicit is False or explicit == "false"
    with st.expander(
        "Pålogging er av" if disabled else "Pålogging er ikke satt opp",
        expanded=True,
    ):
        if disabled:
            st.info(
                "`[galleri.auth] require = false` er satt — appen er åpen uten login. "
                "Fjern/sett `require = true` og legg til passord eller Google-auth for å vise innlogging."
            )
        else:
            st.warning(
                "Ingen innloggingsmetode er konfigurert i Streamlit Secrets, "
                "så appen er åpen uten login-skjerm."
            )
        st.markdown(
            """
For å vise **Logg inn**-skjermen, legg til minst én metode i Cloud Secrets:

**Passord**
```toml
[galleri.auth]
password = "et-sterkt-passord"
```

**og/eller Google** (`[auth]` med `client_id`, `client_secret`, `cookie_secret`,
`redirect_uri` → `…/oauth2callback`, `server_metadata_url`).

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

    st.title("Galleri Uthuset")
    st.subheader("Logg inn")
    st.write(
        "Dette er Hannes private bildearkiv. "
        "Logg inn for å åpne **ditt galleri**."
    )

    has_pwd = password_configured(secrets)
    has_google = google_auth_configured(secrets)

    if not has_pwd and not has_google:
        st.warning("Pålogging er markert som påkrevd, men ingen metode er konfigurert.")
        st.info(
            "Sett `[galleri.auth] password` og/eller Streamlit `[auth]` "
            "(Google) i secrets. Se DEPLOY-STREAMLIT.md."
        )
        st.stop()

    if has_pwd:
        with st.form("passord_login"):
            pwd = st.text_input("Passord", type="password")
            submitted = st.form_submit_button("Logg inn med passord", type="primary")
            if submitted:
                if _verify_password(secrets, pwd):
                    st.session_state[SESSION_AUTH_KEY] = True
                    st.session_state[SESSION_METHOD_KEY] = "password"
                    st.session_state[SESSION_LABEL_KEY] = "passord"
                    st.rerun()
                else:
                    st.error("Feil passord.")

    if has_pwd and has_google:
        st.markdown("---")
        st.caption("eller")

    if has_google:
        st.write("Logg inn med Google-kontoen din.")
        # Navngitt provider hvis [auth.google] finnes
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
            st.caption("Installer `Authlib` (`pip install 'streamlit[auth]'`) og sjekk `[auth]` i secrets.")

    st.stop()
    return False
