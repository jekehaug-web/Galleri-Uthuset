"""Innstillinger: bakgrunn fra arkiv, nett (Lorem Picsum) eller opplasting."""

from __future__ import annotations

import datetime as dt
import io
from typing import Any

import pandas as pd
import streamlit as st
from googleapiclient.http import MediaIoBaseUpload

import drive_auth as da

# Nettbakgrunn: Lorem Picsum (picsum.photos) — gratis, ingen API-nøkkel.
# Alternativ Unsplash krever Access Key; Picsum er valgt for Hanne-fasen.
PICSUM_DOCS = "https://picsum.photos/"
DEFAULT_PICSUM_URL = "https://picsum.photos/id/1015/1920/1080"
SETTINGS_SHEET = "Innstillinger"

SETTING_KEYS = (
    "background_source",  # ingen | arkiv | nett | opplastet
    "background_arkiv_id",
    "background_nett_url",
    "background_upload_id",
    "background_dim",  # 0.0–0.85 overlay darkness
)


def _defaults() -> dict[str, Any]:
    return {
        "background_source": "ingen",
        "background_arkiv_id": "",
        "background_nett_url": DEFAULT_PICSUM_URL,
        "background_upload_id": "",
        "background_dim": "0.45",
    }


def _from_secrets(secrets: Any) -> dict[str, Any]:
    out = {}
    for key in SETTING_KEYS:
        val = da._safe_secrets_get(secrets, "galleri", "settings", key)
        if val is not None and val != "":
            out[key] = str(val)
    return out


def _load_from_sheets(conn) -> dict[str, Any]:
    if conn is None:
        return {}
    try:
        df = conn.read(worksheet=SETTINGS_SHEET, ttl=0)
    except Exception:
        return {}
    if df is None or df.empty:
        return {}
    # Forvent kolonner Nøkkel, Verdi — eller første to kolonner
    cols = list(df.columns)
    if len(cols) < 2:
        return {}
    key_col, val_col = cols[0], cols[1]
    result = {}
    for _, row in df.iterrows():
        k = str(row[key_col]).strip()
        if k in SETTING_KEYS:
            v = row[val_col]
            result[k] = "" if pd.isna(v) else str(v)
    return result


def _save_to_sheets(conn, settings: dict[str, Any]) -> bool:
    if conn is None:
        return False
    rows = [{"Nøkkel": k, "Verdi": settings.get(k, "")} for k in SETTING_KEYS]
    df = pd.DataFrame(rows)
    try:
        conn.update(worksheet=SETTINGS_SHEET, data=df)
        return True
    except Exception:
        pass
    try:
        conn.create(worksheet=SETTINGS_SHEET, data=df)
        return True
    except Exception:
        pass
    try:
        conn.clear(worksheet=SETTINGS_SHEET)
        conn.update(worksheet=SETTINGS_SHEET, data=df)
        return True
    except Exception:
        return False


def load_settings(secrets: Any, conn=None) -> dict[str, Any]:
    """Prioritet: session → lokal toml → Sheets → secrets-defaults → hard defaults."""
    merged = _defaults()
    merged.update(_from_secrets(secrets))
    merged.update({k: str(v) for k, v in da.load_local_config().items() if k in SETTING_KEYS})
    merged.update(_load_from_sheets(conn))
    session = st.session_state.get("galleri_settings")
    if isinstance(session, dict):
        merged.update({k: str(v) for k, v in session.items() if k in SETTING_KEYS and v is not None})
    return merged


def save_settings(updates: dict[str, Any], conn=None) -> dict[str, Any]:
    """Lagre til session, lokal toml og Sheets (når mulig)."""
    current = st.session_state.get("galleri_settings") or {}
    if not isinstance(current, dict):
        current = {}
    cleaned = {k: ("" if v is None else str(v)) for k, v in updates.items() if k in SETTING_KEYS}
    current.update(cleaned)
    st.session_state["galleri_settings"] = current

    local_payload = {k: current.get(k, "") for k in SETTING_KEYS}
    try:
        da.save_local_config(local_payload)
    except Exception:
        pass

    sheets_ok = _save_to_sheets(conn, local_payload)
    current["_sheets_ok"] = sheets_ok
    return current


def resolve_background_url(settings: dict[str, Any]) -> str | None:
    source = (settings.get("background_source") or "ingen").strip().lower()
    if source == "ingen":
        return None
    if source == "arkiv":
        file_id = (settings.get("background_arkiv_id") or "").strip()
        if not file_id or file_id.startswith("local:"):
            # Lokal fil-ref støttes ikke som CSS-url; kun Drive-ID
            return None
        return f"https://drive.google.com/thumbnail?id={file_id}&sz=w1920"
    if source == "nett":
        url = (settings.get("background_nett_url") or "").strip()
        return url or DEFAULT_PICSUM_URL
    if source == "opplastet":
        file_id = (settings.get("background_upload_id") or "").strip()
        if not file_id or file_id.startswith("local:"):
            return None
        return f"https://drive.google.com/thumbnail?id={file_id}&sz=w1920"
    return None


def apply_background_css(settings: dict[str, Any]) -> None:
    url = resolve_background_url(settings)
    try:
        dim = float(settings.get("background_dim") or 0.45)
    except ValueError:
        dim = 0.45
    dim = max(0.0, min(0.85, dim))

    if not url:
        return

    # Escape for CSS url()
    safe = url.replace("\\", "\\\\").replace('"', "%22").replace("'", "%27")
    st.markdown(
        f"""
<style>
[data-testid="stAppViewContainer"] {{
  background-image:
    linear-gradient(rgba(20, 24, 22, {dim}), rgba(20, 24, 22, {dim})),
    url("{safe}");
  background-size: cover;
  background-position: center;
  background-attachment: fixed;
}}
[data-testid="stHeader"] {{
  background: rgba(20, 24, 22, 0.4);
}}
[data-testid="stToolbar"] {{
  background: transparent;
}}
</style>
        """,
        unsafe_allow_html=True,
    )


def _arkiv_options(df: pd.DataFrame) -> list[tuple[str, str]]:
    options: list[tuple[str, str]] = []
    if df is None or df.empty:
        return options
    for _, row in df.iterrows():
        bilde_id = row.get("Bilde_ID")
        if pd.isna(bilde_id) or not str(bilde_id).strip():
            continue
        tittel = row.get("Tittel") or "Uten tittel"
        options.append((str(bilde_id).strip(), str(tittel)))
    return options


def _upload_background(
    drive_service,
    folder_id: str,
    bilde_data: bytes,
    filnavn: str,
) -> str:
    file_metadata = {"name": filnavn, "parents": [folder_id]}
    media = MediaIoBaseUpload(io.BytesIO(bilde_data), mimetype="image/jpeg")
    file = (
        drive_service.files()
        .create(body=file_metadata, media_body=media, fields="id")
        .execute()
    )
    return file.get("id")


def render_innstillinger_tab(
    *,
    secrets: Any,
    conn,
    df: pd.DataFrame,
    drive_service,
    folder_id: str | None,
) -> None:
    st.subheader("Innstillinger")
    st.write("Tilpass hvordan galleriet ser ut. Valgene lagres trygt (lokal toml + Sheets når mulig).")

    settings = load_settings(secrets, conn)
    source = settings.get("background_source") or "ingen"

    st.markdown("### Bakgrunn")
    valg = st.radio(
        "Velg bakgrunn",
        options=["ingen", "arkiv", "nett", "opplastet"],
        index=["ingen", "arkiv", "nett", "opplastet"].index(source)
        if source in ("ingen", "arkiv", "nett", "opplastet")
        else 0,
        format_func=lambda x: {
            "ingen": "Ingen (standard tema)",
            "arkiv": "Fra mitt arkiv",
            "nett": "Fra nett (Lorem Picsum)",
            "opplastet": "Last opp eget bilde",
        }[x],
        horizontal=True,
    )

    updates: dict[str, Any] = {"background_source": valg}

    if valg == "arkiv":
        opts = _arkiv_options(df)
        if not opts:
            st.info("Ingen bilder i arkivet ennå. Registrer et verk først, eller velg en annen kilde.")
        else:
            labels = [f"{tittel} ({fid[:8]}…)" for fid, tittel in opts]
            ids = [fid for fid, _ in opts]
            current = settings.get("background_arkiv_id") or ""
            idx = ids.index(current) if current in ids else 0
            picked = st.selectbox("Velg bilde fra arkivet", options=range(len(ids)), format_func=lambda i: labels[i], index=idx)
            updates["background_arkiv_id"] = ids[picked]
            import image_store as _im

            kind, value = _im.resolve_display_image(ids[picked])
            if kind == "url":
                st.image(value, caption="Forhåndsvisning", use_container_width=True)
            elif kind == "path":
                st.image(str(value), caption="Forhåndsvisning", use_container_width=True)
            else:
                st.caption("Fant ikke bildefil for forhåndsvisning.")

    elif valg == "nett":
        st.caption(
            "Vi bruker **Lorem Picsum** (picsum.photos) — gratis bildekilde uten API-nøkkel. "
            f"Dokumentasjon: {PICSUM_DOCS}"
        )
        st.caption(
            "Unsplash er et alternativ senere (krever Access Key). "
            "Du kan også lime inn en direkte bilde-URL."
        )
        if "bg_nett_url" not in st.session_state:
            st.session_state["bg_nett_url"] = (
                settings.get("background_nett_url") or DEFAULT_PICSUM_URL
            )
        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("Tilfeldig Picsum"):
                seed = int(dt.datetime.now().timestamp()) % 10_000
                st.session_state["bg_nett_url"] = f"https://picsum.photos/seed/{seed}/1920/1080"
                st.rerun()
        with col_b:
            if st.button("Anbefalt landskap"):
                st.session_state["bg_nett_url"] = DEFAULT_PICSUM_URL
                st.rerun()
        url = st.text_input(
            "Bilde-URL",
            key="bg_nett_url",
            help="F.eks. https://picsum.photos/id/1015/1920/1080",
        )
        updates["background_nett_url"] = url
        if url:
            st.image(url, caption="Forhåndsvisning", use_container_width=True)

    elif valg == "opplastet":
        existing = (settings.get("background_upload_id") or "").strip()
        if existing:
            st.caption("Nåværende opplastet bakgrunn:")
            st.image(
                f"https://drive.google.com/thumbnail?id={existing}&sz=w800",
                use_container_width=True,
            )
        uploaded = st.file_uploader(
            "Last opp bakgrunnsbilde",
            type=["png", "jpg", "jpeg", "webp"],
            key="bg_uploader",
        )
        if uploaded is not None:
            if drive_service is None or not folder_id:
                st.warning(
                    "Google Disk er ikke koblet for bakgrunnsopplasting. "
                    "Koble Disk under fanen **Disk**, eller bruk bakgrunn fra nett."
                )
            else:
                if st.button("Lagre opplastet bakgrunn"):
                    try:
                        filnavn = (
                            f"bakgrunn_{dt.datetime.now().strftime('%Y%m%d_%H%M%S')}_"
                            f"{uploaded.name}"
                        )
                        new_id = _upload_background(
                            drive_service,
                            folder_id,
                            uploaded.getvalue(),
                            filnavn,
                        )
                        updates["background_upload_id"] = new_id
                        updates["background_source"] = "opplastet"
                        saved = save_settings(updates, conn)
                        st.success("Bakgrunn lastet opp og lagret.")
                        if not saved.get("_sheets_ok"):
                            st.caption("Lagret lokalt; Sheets-arket «Innstillinger» var ikke tilgjengelig.")
                        st.rerun()
                    except Exception as err:
                        st.error(f"Kunne ikke laste opp: {err}")
        updates["background_upload_id"] = existing

    dim = st.slider(
        "Mørklegging over bakgrunn",
        min_value=0.0,
        max_value=0.85,
        value=float(settings.get("background_dim") or 0.45),
        step=0.05,
        help="Høyere verdi gjør teksten lettere å lese.",
    )
    updates["background_dim"] = f"{dim:.2f}"

    if st.button("Lagre innstillinger", type="primary"):
        saved = save_settings(updates, conn)
        msg = "Innstillinger lagret."
        if saved.get("_sheets_ok"):
            msg += " (synket til Google Sheets-arket «Innstillinger»)"
        else:
            msg += " (lokalt / session — opprett arket «Innstillinger» i regnearket for Cloud-persistens)"
        st.success(msg)
        st.rerun()

    st.markdown("---")
    st.markdown("### Om lagring")
    st.markdown(
        """
- **Lokalt:** `.streamlit/galleri_local.toml` (gitignorert)
- **Sky:** Google Sheets-arket `Innstillinger` (Nøkkel / Verdi), pluss valgfrie standardverdier under `[galleri.settings]` i secrets
- Hemmeligheter (passord, OAuth) ligger bare i Streamlit Secrets — aldri i git
        """
    )
