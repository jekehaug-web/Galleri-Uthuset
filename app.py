import datetime
import json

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

LOCAL_WORKS_PATH = da.STREAMLIT_DIR / "verk_local.json"
MENU_OPTIONS = ["Startside", "Kunstnere", "Galleri", "Kunstnerportal"]
PENDING_TOP_MENU_KEY = "pending_top_menu"


def request_top_menu(target: str) -> None:
    """Be om menybytte før neste script-kjøring (før radio-widget opprettes)."""
    if target in MENU_OPTIONS:
        st.session_state[PENDING_TOP_MENU_KEY] = target


def apply_pending_top_menu() -> None:
    """Må kalles før st.radio(..., key='top_menu')."""
    pending = st.session_state.pop(PENDING_TOP_MENU_KEY, None)
    if pending in MENU_OPTIONS:
        st.session_state["top_menu"] = pending


def get_backup_folder_id() -> str | None:
    """Mappe på Hannes egen Disk (valgfri backup) — ikke primærlager."""
    return da.resolve_folder_id(st.secrets)


def get_connection():
    return st.connection("gsheets", type=GSheetsConnection)


def load_local_works() -> pd.DataFrame:
    if not LOCAL_WORKS_PATH.exists():
        return schema.ensure_schema(None)
    try:
        raw = json.loads(LOCAL_WORKS_PATH.read_text(encoding="utf-8"))
        return schema.ensure_schema(pd.DataFrame(raw))
    except Exception:
        return schema.ensure_schema(None)


def save_local_works(df: pd.DataFrame) -> None:
    da.STREAMLIT_DIR.mkdir(parents=True, exist_ok=True)
    work = schema.ensure_schema(df)
    records = work[schema.SCHEMA_COLUMNS].fillna("").astype(object)
    payload = []
    for _, row in records.iterrows():
        payload.append({col: "" if pd.isna(row[col]) else row[col] for col in schema.SCHEMA_COLUMNS})
    LOCAL_WORKS_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )


class LocalWorksConnection:
    """Lokal fallback når Google Sheets-secrets mangler — samme read/update-API som gsheets."""

    def read(self, worksheet=None, ttl=0):
        return load_local_works()

    def update(self, data=None, worksheet=None, **kwargs):
        payload = data if data is not None else kwargs.get("data")
        if payload is None:
            raise ValueError("Mangler data til lokal lagring.")
        save_local_works(payload if isinstance(payload, pd.DataFrame) else pd.DataFrame(payload))

    def create(self, data=None, worksheet=None, **kwargs):
        self.update(data=data if data is not None else kwargs.get("data"), worksheet=worksheet)

    def clear(self, worksheet=None):
        save_local_works(schema.ensure_schema(None))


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


def _truthy(value: object, default: bool = False) -> bool:
    return schema.is_truthy(value, default=default)


def _work_by_artist(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    work = schema.ensure_schema(df)
    if work.empty:
        return {}
    grouped: dict[str, pd.DataFrame] = {}
    for artist, chunk in work.groupby(work["Kunstner"].fillna("").map(str).str.strip()):
        key = artist or "Ukjent kunstner"
        grouped[key] = chunk
    return dict(sorted(grouped.items(), key=lambda item: item[0].lower()))


@st.fragment(run_every=datetime.timedelta(seconds=12))
def _startside_rotasjon(work: pd.DataFrame) -> None:
    """Roterer utvalgte verk uten helsiders reload (kun denne fragmenten)."""
    rotate_seconds = 12
    st.caption(
        f"Automatisk rotasjon ca. hver {rotate_seconds}. sekund "
        "(kun startside-visningen — Kunstnerportal lastes ikke på nytt)."
    )
    if st.button("🔄 Roter nå", key="startside_roter_naa"):
        st.session_state["startside_rotate_nonce"] = (
            int(st.session_state.get("startside_rotate_nonce", 0)) + 1
        )
        st.rerun(scope="fragment")

    nonce = int(st.session_state.get("startside_rotate_nonce", 0))
    time_bucket = (
        int(datetime.datetime.now(datetime.timezone.utc).timestamp() // rotate_seconds) + nonce
    )

    selected_rows = []
    for _, chunk in _work_by_artist(work).items():
        visible = chunk[chunk["Vis_Paa_Startside"].map(lambda v: _truthy(v, default=True))]
        if visible.empty:
            continue
        take = min(2, len(visible))
        seed = abs(hash(f"{chunk.iloc[0].get('Kunstner', '')}-{time_bucket}")) % 1_000_000
        sampled = visible.sample(n=take, replace=False, random_state=seed)
        selected_rows.append(sampled)

    if not selected_rows:
        st.info("Ingen verk er markert for startside ennå.")
        return

    merged = pd.concat(selected_rows, ignore_index=True)
    cols = st.columns(3)
    for pos, (_, row) in enumerate(merged.iterrows()):
        with cols[pos % 3]:
            artist = row.get("Kunstner") or "Ukjent kunstner"
            title = row.get("Tittel") or "Uten tittel"
            caption = f"{artist} · {title}"
            show_gallery_image(row.get("Bilde_ID"), caption)


def render_startside(df: pd.DataFrame) -> None:
    st.subheader("Felles startside")
    st.caption("Utvalgte verk fra kunstnere. Inntil 2 bilder per kunstner roteres automatisk.")
    cta1, cta2 = st.columns([2, 1])
    with cta1:
        st.info("For å registrere/importere nye verk: åpne **Kunstnerportal** (Galleri admin).")
    with cta2:
        st.button(
            "Åpne Kunstnerportal",
            type="primary",
            use_container_width=True,
            on_click=request_top_menu,
            args=("Kunstnerportal",),
            key="cta_open_kunstnerportal",
        )
    work = schema.ensure_schema(df)
    if work.empty:
        st.info("Ingen verk registrert ennå. Bruk Kunstnerportal → Galleri admin.")
        return
    # Viktig: ingen <meta refresh> — den lastet hele appen på nytt hvert ~12. sekund.
    _startside_rotasjon(work)


def render_kunstnere(df: pd.DataFrame) -> None:
    st.subheader("Kunstnere")
    grouped = _work_by_artist(df)
    if not grouped:
        st.info("Ingen kunstnere registrert ennå.")
        return
    artist_names = list(grouped.keys())
    chosen = st.selectbox("Velg kunstner", options=artist_names)
    subset = grouped[chosen]
    subset = subset[subset["Vis_Paa_Kunstnerside"].map(lambda v: _truthy(v, default=True))]
    if subset.empty:
        st.info("Denne kunstneren har ingen verk markert for visning.")
        return
    cols = st.columns(3)
    for pos, (_, row) in enumerate(subset.iterrows()):
        with cols[pos % 3]:
            caption = f"{row.get('Tittel') or 'Uten tittel'} - {row.get('Pris') or 0},-"
            show_gallery_image(row.get("Bilde_ID"), caption)


def render_galleri_butikk(df: pd.DataFrame) -> None:
    st.subheader("Galleri")
    st.caption("Nettbutikk-visning av verk som er markert for salg.")
    work = schema.ensure_schema(df)
    if work.empty:
        st.info("Ingen verk registrert ennå.")
        return
    mask_shop = work["Vis_I_Nettbutikk"].map(lambda v: _truthy(v, default=True))
    mask_sale = work["Status"].eq(schema.STATUS_I_GALLERIET_TIL_SALGS)
    subset = work[mask_shop & mask_sale]
    if subset.empty:
        st.info("Ingen verk er klare for salg i nettbutikken ennå.")
        return
    cols = st.columns(3)
    for pos, (_, row) in enumerate(subset.iterrows()):
        with cols[pos % 3]:
            artist = row.get("Kunstner") or "Ukjent kunstner"
            caption = f"{row.get('Tittel') or 'Uten tittel'} · {artist} · {row.get('Pris') or 0},-"
            show_gallery_image(row.get("Bilde_ID"), caption)
            st.caption(f"Status: {row.get('Status') or ''}")
            st.caption(f"Ta kontakt for kjøp av «{row.get('Tittel') or 'verket'}».")


def render_artist_workspace(
    conn,
    store,
    storage_status,
    drive_service,
    backup_folder_id,
    *,
    sheets_ok: bool,
) -> None:
    if not auth_gate.render_login_gate(st.secrets):
        st.stop()
    auth_gate.render_user_chip()
    st.subheader("Kunstnerportal")
    st.caption("Her registrerer og administrerer du verk (import, metadata, eget galleri).")
    if not auth_gate.auth_required(st.secrets):
        auth_gate.render_auth_setup_banner(st.secrets)
    if not sheets_ok:
        st.warning(
            "Google Sheets er ikke koblet — verk lagres lokalt "
            "(`.streamlit/verk_local.json` + bilder i `.streamlit/media/`). "
            "Sett `[connections.gsheets]` i secrets for sky-persistens."
        )
    status = wizard_drive.render_connection_banner()

    df = hent_data(conn)
    tab_admin, tab_registrer, tab_galleri, tab_rapport, tab_backup, tab_innstillinger = st.tabs(
        [
            "🛠️ Galleri admin",
            "➕ Registrer Verk",
            "🖼️ Mitt galleri",
            "📊 Rapporter & Statistikk",
            "☁️ Backup / Disk",
            "⚙️ Innstillinger",
        ]
    )

    with tab_admin:
        galleri_admin.render_galleri_admin_tab(
            conn=conn,
            df=df,
            store=store,
            clear_cache=hent_data.clear,
        )

    with tab_registrer:
        st.subheader("Registrer nytt kunstverk")
        if store is None or not store.ready:
            st.error(
                "Bildelager er ikke klart. Sjekk at `[connections.gsheets]` "
                "(service account) ligger i Streamlit Secrets, eller kjør lokalt "
                "så bilder kan lagres under `.streamlit/media/`."
            )
        elif store.status.backend == "local":
            st.caption("Bilder lagres lokalt under `.streamlit/media/` (midlertidig uten secrets).")
        else:
            st.caption("Bilder lagres i appens sky-lager. Egen Disk er valgfri backup.")

        with st.form("hoved_skjema", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                tittel = st.text_input("Tittel på verket")
                kunstner = st.text_input("Kunstner")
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
            vis_start = st.checkbox("Vis på felles startside", value=True)
            vis_kunstner = st.checkbox("Vis på kunstnerside", value=True)
            vis_butikk = st.checkbox("Vis i nettbutikk", value=True)

            if st.form_submit_button("Lagre verk"):
                if store is None or not store.ready:
                    st.error("Kan ikke lagre bilder: mangler app-lager.")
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
                                    "Kunstner": kunstner,
                                    "Pris": pris,
                                    "Status": schema.normalize_status(status_verk),
                                    "Vis_Paa_Startside": "ja" if vis_start else "nei",
                                    "Vis_Paa_Kunstnerside": "ja" if vis_kunstner else "nei",
                                    "Vis_I_Nettbutikk": "ja" if vis_butikk else "nei",
                                    "Kjøper": kjøper,
                                    "Bilde_ID": bilde_id,
                                    "Notater": notater,
                                }
                            )
                            ny_rad = pd.DataFrame([ny])
                            oppdatert = schema.ensure_schema(pd.concat([df, ny_rad], ignore_index=True))
                            conn.update(data=oppdatert[schema.SCHEMA_COLUMNS])
                            hent_data.clear()
                            where = "Sheets" if sheets_ok else "lokalt"
                            st.success(f"«{tittel}» er lagret ({where}).")
                    except Exception as err:
                        st.error(f"Kunne ikke lagre: {err}")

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
                        st.write(f"**Kunstner:** {row.get('Kunstner') or 'Ukjent'}")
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

    with tab_rapport:
        st.header("Oversikt")
        if df.empty:
            st.info("Ingen data å vise.")
        else:
            total = pd.to_numeric(df["Pris"], errors="coerce").fillna(0).sum()
            st.metric("Total verdi i galleriet", f"{total:,.0f},- NOK")
            st.dataframe(df, use_container_width=True)

    with tab_backup:
        st.info(
            f"App-lager nå: **{storage_status.backend}**"
            + (f" · mappe «{storage_status.folder_name}»" if storage_status.folder_name else "")
            + (" · varig" if storage_status.durable else " · ikke Cloud-varig")
        )
        show = st.session_state.get("show_wizard", True)
        if not status.get("using_own_drive"):
            show = True
        toggle = st.toggle("Vis veiviser for egen Disk (backup)", value=show)
        st.session_state["show_wizard"] = toggle
        if toggle:
            wizard_drive.render_wizard()
        elif drive_service is not None and backup_folder_id:
            if st.button("Oppdater «sist sikkerhetskopiert» nå"):
                stamp = da.mark_backup_now()
                st.success(f"Markert: {stamp}")
                st.rerun()

    with tab_innstillinger:
        innstillinger.render_innstillinger_tab(
            secrets=st.secrets,
            conn=conn,
            df=df,
            drive_service=drive_service or (store._sa_service if store else None),
            folder_id=backup_folder_id or (storage_status.folder_id or ""),
        )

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

status = da.connection_status(st.secrets)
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
    where = (
        "Shared Drive"
        if storage_status.using_shared_drive
        else "Drive-mappe (uten Shared Drive — risiko for SA-kvote 403)"
    )
    st.caption(
        f"Bildelager: {where} «{storage_status.folder_name or storage_status.folder_id}». "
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
    st.markdown(image_store.SA_QUOTA_GUIDANCE_NO)

# Bakgrunn fra innstillinger (før tabs)
bg_settings = innstillinger.load_settings(st.secrets, conn if sheets_ok else None)
innstillinger.apply_background_css(bg_settings)

# Verk-data: Sheets når mulig, ellers lokal JSON så registrering fortsatt fungerer.
works_conn = conn if sheets_ok and conn is not None else LocalWorksConnection()
df = hent_data(works_conn)

st.title("Galleri Uthuset")
apply_pending_top_menu()
if "top_menu" not in st.session_state:
    st.session_state["top_menu"] = "Startside"
menu = st.radio(
    "Meny",
    options=MENU_OPTIONS,
    horizontal=True,
    key="top_menu",
)

if menu == "Startside":
    render_startside(df)
elif menu == "Kunstnerportal":
    render_artist_workspace(
        works_conn,
        store,
        storage_status,
        drive_service,
        backup_folder_id,
        sheets_ok=sheets_ok,
    )
elif menu == "Kunstnere":
    render_kunstnere(df)
else:
    render_galleri_butikk(df)
