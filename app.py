import datetime
import json

import pandas as pd
import streamlit as st
from streamlit_gsheets import GSheetsConnection

import arkiv_visning
import auth_gate
import drive_auth as da
import galleri_admin
import galleri_schema as schema
import image_store
import innstillinger
import kunstner_arkiv
import ui_theme
import wizard_drive

st.set_page_config(page_title="Galleri Uthuset", page_icon="🖼️", layout="wide")

# Google-OIDC: fyll inn Googles metadata-URL før login-knappen.
auth_gate.ensure_google_oidc_defaults()
# Disk-OAuth: bytt ?code= mot token uansett hvilken side Google lander på.
wizard_drive.handle_oauth_callback_early()
wizard_drive.render_drive_callback_banner()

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
    """Mappe på kunstnerens egen Disk (midlertidig bildelager)."""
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
    Hent *brukerens* Drive (OAuth) for midlertidig bildelager.
    image_store bruker denne koblingen når Disk er klar.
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
def hent_data(_conn, cache_scope: str = "alle"):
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
        st.caption("Ingen verk er markert for startside ennå.")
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
    ui_theme.render_brand_hero(
        lede="Et felles rom for verkene — rolige flater, tydelig merkevare, lite teknisk støy."
    )
    st.button(
        "Gå til Kunstnerportal",
        type="primary",
        on_click=request_top_menu,
        args=("Kunstnerportal",),
        key="cta_open_kunstnerportal",
    )
    work = schema.ensure_schema(df)
    st.markdown('<div class="gu-section-label">Utvalgte verk</div>', unsafe_allow_html=True)
    if work.empty:
        st.caption("Ingen verk registrert ennå. Åpne Kunstnerportal for å legge inn det første.")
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
    sheets_error: str | None = None,
) -> None:
    if not auth_gate.render_login_gate(st.secrets):
        st.stop()
    auth_gate.render_user_chip()
    ui_theme.render_brand_hero(
        lede="Registrer verk, se ditt galleri og lagre trygt — uten unødvendig teknisk støy."
    )
    st.markdown('<div class="gu-section-label">Kunstnerportal</div>', unsafe_allow_html=True)
    if not auth_gate.auth_required(st.secrets):
        auth_gate.render_auth_setup_banner(st.secrets)

    sheets_conn = conn if sheets_ok else None
    all_works = hent_data(conn, "alle")
    artist = kunstner_arkiv.render_post_login_artist_gate(
        sheets_conn=sheets_conn,
        works_df=all_works,
    )
    if artist is None:
        st.stop()
    kunstner_arkiv.render_artist_chip(artist)
    conn = kunstner_arkiv.ArtistScopedConnection(conn, artist)
    artist_name = str(artist.get("navn") or "").strip()

    if not sheets_ok:
        with st.expander("Lokal lagring er aktiv", expanded=False):
            st.caption(
                "Google Sheets er ikke koblet ennå. Verk lagres lokalt "
                "(.streamlit/verk_local.json + bilder). Johnny kan legge inn "
                "`[connections.gsheets]` i secrets for sky-persistens."
            )
            if sheets_error:
                st.code(sheets_error)
    status = da.connection_status(st.secrets)
    if storage_status.backend == "oauth_drive":
        st.success(storage_status.message)
    elif storage_status.backend == "local":
        st.warning(storage_status.message)
    with st.expander("Google Disk for bilder", expanded=storage_status.backend != "oauth_drive"):
        wizard_drive.render_connection_banner()

    df = hent_data(conn, f"kunstner:{artist.get('id') or ''}")
    tab_labels = [
        "Galleri admin",
        "Registrer verk",
        "Mitt galleri",
        "Oversikt",
        "Disk",
        "Innstillinger",
    ]
    tab_default = "Disk" if st.session_state.pop("drive_open_disk_tab", None) else None
    tab_admin, tab_registrer, tab_galleri, tab_rapport, tab_backup, tab_innstillinger = st.tabs(
        tab_labels,
        default=tab_default,
        key="kunstnerportal_faner",
    )

    with tab_admin:
        galleri_admin.render_galleri_admin_tab(
            conn=conn,
            df=df,
            store=store,
            clear_cache=hent_data.clear,
            default_kunstner=artist_name,
        )

    with tab_registrer:
        st.subheader("Registrer nytt kunstverk")
        if store is None or not store.ready:
            st.error(
                "Bildelager er ikke klart. Koble Google Disk under fanen **Disk**, "
                "eller kjør lokalt så bilder kan lagres under `.streamlit/media/`."
            )
        elif store.status.backend == "oauth_drive":
            st.caption(store.status.message)
        elif store.status.backend == "local":
            st.warning(
                "Google Disk er ikke koblet. Bilder lagres lokalt som reserve. "
                "Åpne fanen **Disk** for å koble kunstnerens egen Disk."
            )
        else:
            st.caption(store.status.message)

        with st.form("hoved_skjema", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                tittel = st.text_input("Tittel på verket")
                kunstner = st.text_input("Kunstner", value=artist_name)
                pris = st.number_input("Pris (NOK)", min_value=0, step=100)
                status_verk = st.selectbox("Salgsstatus", schema.STATUS_OPTIONS)
                arbeidsstatus = st.selectbox(
                    "Hvor er verket i arbeidet?",
                    schema.ARBEIDSSTATUS_OPTIONS,
                    help="Ny, under arbeid, ferdig eller arkivert — uavhengig av salg.",
                )
            with col2:
                dato_opprettet = st.date_input("Dato opprettet", datetime.date.today())
                serie = st.text_input(
                    "Serie / prosjekt",
                    placeholder="F.eks. Vinterlys",
                    help="Verk i samme serie vises sammen i galleriet.",
                )
                kjente = schema.unique_series(df)
                if kjente:
                    st.caption("Serier du allerede bruker: " + ", ".join(kjente))
                tagger = st.text_input(
                    "Egne stikkord",
                    placeholder="F.eks. kyst, kveld, stillhet",
                    help="Skriv dine egne ord, skilt med komma.",
                )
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
                        with st.spinner("Lagrer verk…"):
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
                                    "Kunstner": kunstner or artist_name,
                                    "Kunstner_ID": artist.get("id") or "",
                                    "Pris": pris,
                                    "Status": schema.normalize_status(status_verk),
                                    "Vis_Paa_Startside": "ja" if vis_start else "nei",
                                    "Vis_Paa_Kunstnerside": "ja" if vis_kunstner else "nei",
                                    "Vis_I_Nettbutikk": "ja" if vis_butikk else "nei",
                                    "Kjøper": kjøper,
                                    "Bilde_ID": bilde_id,
                                    "Notater": notater,
                                    "Serie": schema.normalize_serie(serie),
                                    "Tagger": schema.format_tags(tagger),
                                    "Arbeidsstatus": schema.normalize_arbeidsstatus(arbeidsstatus),
                                    "Historikk": schema.seed_history_from_status(
                                        status=status_verk,
                                        buyer=kjøper,
                                        price=pris,
                                        dato=dato_opprettet.strftime("%Y-%m-%d"),
                                    ),
                                }
                            )
                            ny_rad = pd.DataFrame([ny])
                            oppdatert = schema.ensure_schema(pd.concat([df, ny_rad], ignore_index=True))
                            conn.update(data=oppdatert[schema.SCHEMA_COLUMNS])
                            hent_data.clear()
                            if store.status.backend == "oauth_drive":
                                where = "på Google Disk"
                            elif store.status.backend == "service_account_drive":
                                where = "i sky-lager"
                            else:
                                where = "lokalt (Disk ikke koblet)"
                            if not sheets_ok:
                                where += ", verkdata lokalt"
                            st.success(f"«{tittel}» er lagret ({where}).")
                    except Exception as err:
                        st.error(f"Kunne ikke lagre: {err}")

    with tab_galleri:
        arkiv_visning.render_mitt_galleri(df)

    with tab_rapport:
        st.header("Oversikt")
        if df.empty:
            st.info("Ingen data å vise.")
        else:
            total = pd.to_numeric(df["Pris"], errors="coerce").fillna(0).sum()
            st.metric("Total verdi i galleriet", f"{total:,.0f},- NOK")
            st.dataframe(df, use_container_width=True)

    with tab_backup:
        st.subheader("Google Disk")
        if storage_status.backend == "oauth_drive":
            st.success(storage_status.message)
        elif storage_status.backend == "local":
            st.warning(storage_status.message)
        else:
            st.info(storage_status.message)
        st.caption(
            "Til produksjonsversjonen er klar, er kunstnerens egen Disk det midlertidige bildelageret. "
            "Metadata ligger fortsatt i Google Sheets når det er koblet."
        )
        show = st.session_state.get("show_wizard", True)
        if not status.get("using_own_drive"):
            show = True
        toggle = st.toggle("Vis veiviser for Google Disk", value=show)
        st.session_state["show_wizard"] = toggle
        if toggle:
            wizard_drive.render_wizard()
        elif drive_service is not None and backup_folder_id:
            if st.button("Oppdater «sist lagret på Disk» nå"):
                stamp = da.mark_backup_now()
                st.success(f"Markert: {stamp}")
                st.rerun()

    with tab_innstillinger:
        innstillinger.render_innstillinger_tab(
            secrets=st.secrets,
            conn=conn,
            df=df,
            drive_service=drive_service
            or (store._oauth_service if store else None)
            or (store._sa_service if store else None),
            folder_id=backup_folder_id or (storage_status.folder_id or ""),
        )


sheets_ok = True
sheets_error: str | None = None
drive_service = None  # bruker-OAuth (midlertidig Disk-lager)
drive_mode = "none"
backup_folder_id = get_backup_folder_id()
conn = None
store: image_store.ImageStore | None = None

try:
    conn = get_connection()
except Exception as error:
    sheets_ok = False
    sheets_error = str(error)

# Uten service account kan et offentlig ark leses, men ikke skrives.
# Da skal registrering falle tilbake til lokal JSON, ikke stoppe.
if sheets_ok and not image_store.service_account_configured(st.secrets):
    sheets_ok = False
    sheets_error = (
        "Google Sheets mangler service account. "
        "Verk lagres lokalt i .streamlit/verk_local.json."
    )
    conn = None

status = da.connection_status(st.secrets)
drive_mode = status["mode"]

# Bruker-Drive (OAuth) — feil her skal ikke blokkere import; da brukes lokalt lager
try:
    if status.get("mode") == "oauth" or status.get("token_present"):
        drive_service, drive_mode = obtain_user_drive()
except Exception:
    drive_service = None
    drive_mode = "none"

# Midlertidig primærlager: egen Disk når koblet, ellers Shared Drive eller lokalt
store = image_store.ImageStore(
    st.secrets,
    backup_drive_service=drive_service,
    user_drive_service=drive_service,
)
storage_status = store.status

# Bakgrunn fra innstillinger (før meny) + kunstnervennlig base-tema
bg_settings = innstillinger.load_settings(st.secrets, conn if sheets_ok else None)
has_custom_bg = innstillinger.resolve_background_url(bg_settings) is not None
ui_theme.apply_base_theme_css(has_custom_background=has_custom_bg)
innstillinger.apply_background_css(bg_settings)

# Verk-data: Sheets når mulig, ellers lokal JSON så registrering fortsatt fungerer.
works_conn = conn if sheets_ok and conn is not None else LocalWorksConnection()
df = hent_data(works_conn, "alle")

apply_pending_top_menu()
if "top_menu" not in st.session_state:
    st.session_state["top_menu"] = "Startside"
menu = st.radio(
    "Meny",
    options=MENU_OPTIONS,
    horizontal=True,
    key="top_menu",
)

# Teknisk status: kollapset for kunstner; åpen bare ved lagring som ikke er klar.
# Skjul den på innloggingsskjermen, så Kunstnerportalen starter med Logg inn.
portal_locked = (
    menu == "Kunstnerportal"
    and auth_gate.auth_required(st.secrets)
    and not auth_gate.is_authenticated(st.secrets)
)
if (not portal_locked) and storage_status.backend not in {
    "oauth_drive",
    "service_account_drive",
    "local",
}:
    with st.expander(
        "Teknisk status (lagring)",
        expanded=storage_status.backend not in {"oauth_drive", "service_account_drive", "local"},
    ):
        if storage_status.backend == "oauth_drive":
            st.caption(
                f"Bildelager: Google Disk «{storage_status.folder_name or storage_status.folder_id}»."
            )
        elif storage_status.backend == "service_account_drive":
            where = "Shared Drive" if storage_status.using_shared_drive else "Drive-mappe"
            st.caption(
                f"Bildelager: {where} «{storage_status.folder_name or storage_status.folder_id}»."
            )
        elif storage_status.backend == "local":
            st.caption(storage_status.message)
            if storage_status.detail:
                st.caption(storage_status.detail)
        else:
            st.error(storage_status.message)
            st.markdown(image_store.DRIVE_NOT_CONNECTED_NO)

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
        sheets_error=sheets_error,
    )
elif menu == "Kunstnere":
    render_kunstnere(df)
else:
    render_galleri_butikk(df)
