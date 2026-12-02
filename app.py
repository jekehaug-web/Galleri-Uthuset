import datetime

import pandas as pd
import streamlit as st
from streamlit_gsheets import GSheetsConnection

import auth_gate
import drive_auth as da
import galleri_admin
import galleri_schema as schema
import image_store
import innstillinger
import wizard_drive

st.set_page_config(page_title="Galleri Uthuset", page_icon="🎨", layout="wide")


def get_backup_folder_id() -> str | None:
    """Mappe på Hannes egen Disk (valgfri backup) — ikke primærlager."""
    return da.resolve_folder_id(st.secrets)


def get_connection():
    return st.connection("gsheets", type=GSheetsConnection)


@st.cache_resource
def _cached_drive(mode: str, folder_key: str):
    """Cache Drive-klient per modus. folder_key bustes når mappe endres."""
    service, resolved = da.get_drive_service(st.secrets, prefer=mode if mode != "auto" else None)
    return service, resolved


def obtain_user_drive():
    """
    Hent *brukerens* Drive (OAuth) for valgfri backup.
    Primærlager går via image_store (service account), ikke hit.
    """
    mode = da.resolve_drive_mode(st.secrets)
    if mode != "oauth":
        return None, "none"
    folder_key = get_backup_folder_id() or "oauth"
    try:
        return _cached_drive("oauth", folder_key)
    except Exception:
        return da.get_drive_service(st.secrets, prefer="oauth")


@st.cache_data(ttl=30)
def hent_data(_conn):
    try:
        raw = _conn.read(ttl=0)
    except Exception:
        raw = None
    return schema.ensure_schema(raw)


def show_gallery_image(bilde_id, caption: str) -> None:
    kind, value = image_store.resolve_display_image(bilde_id)
    if kind == "url":
        st.image(value, caption=caption)
    elif kind == "path":
        st.image(str(value), caption=caption)
    else:
        st.info(f"Mangler bilde for «{caption}»")


# --- Pålogging: etter login lander vi på eget galleri (første fane) ---
if not auth_gate.render_login_gate(st.secrets):
    st.stop()

auth_gate.render_user_chip()

st.title("Galleri Uthuset")
st.caption("Mitt bildearkiv")

# Synlig når auth-secrets mangler (ikke blank «ingen login»)
if not auth_gate.auth_required(st.secrets):
    auth_gate.render_auth_setup_banner(st.secrets)

sheets_ok = True
drive_service = None  # bruker-OAuth (backup)
drive_mode = "none"
backup_folder_id = get_backup_folder_id()
conn = None
store: image_store.ImageStore | None = None

try:
    conn = get_connection()
except Exception as error:
    sheets_ok = False
    st.error("Kunne ikke koble til Google Sheets. Sjekk Streamlit Secrets.")
    st.caption(str(error))
    st.info(
        "Lokalt: kjør `python scripts/setup-streamlit-secrets.py`. "
        "Sky: lim inn secrets fra `.streamlit/secrets-for-streamlit-cloud.toml` i Streamlit Cloud."
    )

status = wizard_drive.render_connection_banner()
drive_mode = status["mode"]

# Valgfri bruker-Drive (backup) — feil her skal ikke blokkere import
try:
    if status.get("mode") == "oauth" or status.get("token_present"):
        drive_service, drive_mode = obtain_user_drive()
except Exception as error:
    drive_service = None
    drive_mode = "none"
    if status.get("oauth_client_ready"):
        st.caption(f"Egen Disk (backup) er ikke klar: {error}")

# Primærlager: app-eiet (SA Drive) — krever ikke Hannes OAuth
store = image_store.ImageStore(st.secrets, backup_drive_service=drive_service)
storage_status = store.status

if storage_status.backend == "service_account_drive":
    st.caption(
        f"Bildelager: app-mappe «{storage_status.folder_name or storage_status.folder_id}». "
        + (
            "Backup til egen Disk er aktiv."
            if storage_status.backup_ready and drive_service
            else "Egen Disk er valgfri backup (Backup / Disk)."
        )
    )
elif storage_status.backend == "local":
    st.warning(storage_status.message)
    if storage_status.detail:
        st.caption(storage_status.detail)
else:
    st.error(storage_status.message)

# Bakgrunn fra innstillinger (før tabs)
bg_settings = innstillinger.load_settings(st.secrets, conn if sheets_ok else None)
innstillinger.apply_background_css(bg_settings)

if not sheets_ok:
    st.stop()

df = hent_data(conn)

tab_galleri, tab_admin, tab_registrer, tab_rapport, tab_backup, tab_innstillinger = st.tabs(
    [
        "🖼️ Galleri",
        "🛠️ Galleri admin",
        "➕ Registrer Verk",
        "📊 Rapporter & Statistikk",
        "☁️ Backup / Disk",
        "⚙️ Innstillinger",
    ]
)

with tab_galleri:
    st.subheader("Mitt galleri")
    if df.empty:
        st.info("Galleriet er tomt. Gå til «Galleri admin» for å legge inn det første maleriet!")
    else:
        cols = st.columns(3)
        for pos, (_, row) in enumerate(df.iterrows()):
            with cols[pos % 3]:
                caption = f"{row['Tittel']} - {row['Pris']},-"
                show_gallery_image(row.get("Bilde_ID"), caption)

                with st.expander("Se detaljer"):
                    st.write(f"**Status:** {row['Status']}")
                    if row.get("Type"):
                        st.write(f"**Type:** {row['Type']}")
                    if row.get("Størrelse"):
                        st.write(f"**Størrelse:** {row['Størrelse']}")
                    if row.get("Ferdig_Dato"):
                        st.write(f"**Ferdig dato:** {row['Ferdig_Dato']}")
                    if row["Status"] == schema.STATUS_SOLGT:
                        st.write(f"**Kjøper:** {row['Kjøper']}")
                    elif row["Status"] == schema.STATUS_GITT_BORT and row.get("Kjøper"):
                        st.write(f"**Mottaker:** {row['Kjøper']}")
                    st.write(f"**Notater:** {row['Notater']}")
                st.divider()

with tab_admin:
    galleri_admin.render_galleri_admin_tab(
        conn=conn,
        df=df,
        store=store,
        clear_cache=hent_data.clear,
    )

with tab_registrer:
    st.subheader("Registrer nytt kunstverk")
    st.caption(
        "Enklere skjema. For full metadata (type, størrelse, ferdig dato) "
        "og redigering av eksisterende verk: bruk **Galleri admin**."
    )
    if store is None or not store.ready:
        st.error(
            "Bildelager er ikke klart. Sjekk at `[connections.gsheets]` "
            "(service account) ligger i Streamlit Secrets."
        )
    elif store.status.backend == "local":
        st.warning(
            "Lokal midlertidig lagring. På Streamlit Cloud forsvinner filer ved restart "
            "— bruk service account (Sheets-secrets) som app-lager."
        )
    else:
        st.caption("Bilder lagres i appens sky-lager. Egen Disk er valgfri backup.")

    with st.form("hoved_skjema", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            tittel = st.text_input("Tittel på verket")
            pris = st.number_input("Pris (NOK)", min_value=0, step=100)
            status_verk = st.selectbox("Status", schema.STATUS_OPTIONS)
        with col2:
            dato_opprettet = st.date_input("Dato opprettet", datetime.date.today())
            st.write("Legg til bilde:")
            bilde_kamera = st.camera_input("Bruk kamera")
            bilde_fil = st.file_uploader("Eller velg fil", type=["png", "jpg", "jpeg"])
            valgt_bilde = bilde_kamera if bilde_kamera else bilde_fil

        kjøper = st.text_input("Kjøper / mottaker (hvis solgt eller gitt bort)")
        notater = st.text_area("Beskrivelse / Teknikk")

        if st.form_submit_button("Lagre permanent i skyen"):
            if store is None or not store.ready:
                st.error(
                    "Kan ikke lagre bilder: mangler app-lager. "
                    "Sett opp service account under `[connections.gsheets]` i Secrets."
                )
            elif not tittel or not valgt_bilde:
                st.warning("Fyll ut tittel og legg ved et bilde.")
            else:
                try:
                    with st.spinner("Lagrer bilde og oppdaterer database…"):
                        filnavn = (
                            f"{tittel}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                        )
                        bilde_id = store.store(valgt_bilde.getvalue(), filnavn)
                        ny = schema.empty_row()
                        ny.update(
                            {
                                "Dato_Opprettet": dato_opprettet.strftime("%Y-%m-%d"),
                                "Ferdig_Dato": dato_opprettet.strftime("%Y-%m-%d"),
                                "Tittel": tittel,
                                "Pris": pris,
                                "Status": schema.normalize_status(status_verk),
                                "Kjøper": kjøper,
                                "Bilde_ID": bilde_id,
                                "Notater": notater,
                            }
                        )
                        ny_rad = pd.DataFrame([ny])
                        oppdatert = schema.ensure_schema(
                            pd.concat([df, ny_rad], ignore_index=True)
                        )
                        conn.update(data=oppdatert[schema.SCHEMA_COLUMNS])
                        hent_data.clear()
                        where = (
                            "app-lager + Sheets"
                            if store.status.backend == "service_account_drive"
                            else "lokalt lager + Sheets (ikke Cloud-varig)"
                        )
                        st.success(f"«{tittel}» er lagret ({where}).")
                except Exception as err:
                    st.error(f"Kunne ikke lagre: {err}")

with tab_rapport:
    st.header("Oversikt")
    if df.empty:
        st.info("Ingen data å vise.")
    else:
        total = pd.to_numeric(df["Pris"], errors="coerce").fillna(0).sum()
        st.metric("Total verdi i galleriet", f"{total:,.0f},- NOK")
        st.dataframe(df, use_container_width=True)

with tab_backup:
    st.markdown(
        """
**Primærlager** for bilder er appens egen sky-mappe (service account).
Fanen under kobler **valgfri backup** til **Hannes egen Google Disk**.
Metadata (tittel, status, kjøper) ligger i Google Sheets.
        """
    )
    st.info(
        f"App-lager nå: **{storage_status.backend}**"
        + (
            f" · mappe «{storage_status.folder_name}»"
            if storage_status.folder_name
            else ""
        )
        + (" · varig" if storage_status.durable else " · ikke Cloud-varig")
    )
    show = st.session_state.get("show_wizard", True)
    if not status.get("using_own_drive"):
        show = True
    toggle = st.toggle("Vis veiviser for egen Disk (backup)", value=show)
    st.session_state["show_wizard"] = toggle

    if toggle:
        wizard_drive.render_wizard()
    else:
        st.subheader("Tilkoblingsstatus (backup)")
        st.json(
            {
                "modus": status["mode"],
                "egen_disk": status["using_own_drive"],
                "epost": status.get("connected_email"),
                "mappe": status.get("folder_name") or status.get("folder_id"),
                "sist_backup": status.get("last_backup"),
                "app_lager": storage_status.backend,
            }
        )
        if drive_service is not None and backup_folder_id:
            if st.button("Oppdater «sist sikkerhetskopiert» nå"):
                stamp = da.mark_backup_now()
                st.success(f"Markert: {stamp}")
                st.rerun()
            try:
                q = f"'{backup_folder_id}' in parents and trashed=false"
                res = (
                    drive_service.files()
                    .list(q=q, pageSize=20, fields="files(id,name,modifiedTime)", orderBy="modifiedTime desc")
                    .execute()
                )
                files = res.get("files", [])
                st.markdown("#### Siste filer i backup-mappen")
                if not files:
                    st.caption("Mappen er tom.")
                else:
                    st.dataframe(pd.DataFrame(files), use_container_width=True)
            except Exception as err:
                st.caption(f"Kunne ikke liste mappeinnhold: {err}")

with tab_innstillinger:
    innstillinger.render_innstillinger_tab(
        secrets=st.secrets,
        conn=conn,
        df=df,
        drive_service=drive_service or (store._sa_service if store else None),
        folder_id=backup_folder_id or (storage_status.folder_id or ""),
    )
