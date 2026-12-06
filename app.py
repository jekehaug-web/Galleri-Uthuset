import datetime

import pandas as pd
import streamlit as st
from streamlit_gsheets import GSheetsConnection

import auth_gate
import drive_auth as da
import galleri_access as access
import galleri_admin
import galleri_schema as schema
import image_store
import innstillinger
import wizard_drive

st.set_page_config(page_title="Galleri Uthuset", page_icon="🎨", layout="wide")


def render_wordmark() -> None:
    """Tekstplassholder for logo. Logo er ikke klar i fase 1."""
    st.markdown(
        """
<div style="padding:0.15rem 0 0.35rem 0;">
  <div style="font-size:1.35rem;letter-spacing:0.16em;font-weight:600;text-transform:uppercase;line-height:1.2;">
    Galleri Uthuset
  </div>
</div>
        """,
        unsafe_allow_html=True,
    )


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


def render_startside(df: pd.DataFrame) -> None:
    st.subheader("Felles startside")
    st.caption("Utvalgte verk fra kunstnere. Inntil 2 bilder per kunstner roteres automatisk.")
    rotate_seconds = 12
    st.markdown(
        f"<meta http-equiv='refresh' content='{rotate_seconds}'>",
        unsafe_allow_html=True,
    )
    st.caption(f"Automatisk rotasjon ca. hver {rotate_seconds}. sekund.")
    work = schema.ensure_schema(df)
    if work.empty:
        st.info("Ingen verk registrert ennå.")
        return
    if st.button("🔄 Roter nå"):
        st.rerun()

    # Ny miks hvert tidsvindu uten server-side state.
    time_bucket = int(datetime.datetime.now(datetime.timezone.utc).timestamp() // rotate_seconds)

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


def render_artist_workspace(conn, store, storage_status, drive_service, backup_folder_id) -> None:
    if not auth_gate.render_login_gate(st.secrets):
        st.stop()
    user = auth_gate.current_user(st.secrets)
    if not access.can_access_workspace(user):
        st.stop()
    assert user is not None
    directory = access.load_directory(st.secrets)
    auth_gate.render_user_chip()
    if user.role == access.ROLE_ADMIN:
        st.subheader("Administrasjon")
        st.caption("Du ser og kan endre verk for alle kunstnere.")
        wizard_drive.render_connection_banner()
    else:
        artist_name = access.artist_display_name(directory, user.artist_id, fallback=user.navn)
        st.subheader("Ditt galleri")
        st.caption(f"Du kan bare se og endre verk for {artist_name}.")
    status = da.connection_status(st.secrets)

    df_all = hent_data(conn)
    df = access.filter_dataframe(
        df_all,
        user,
        default_artist_id=directory.default_artist_id,
    )
    tab_labels = [
        "🖼️ Galleri",
        "🛠️ Galleri admin",
        "➕ Registrer Verk",
        "📊 Rapporter & Statistikk",
        "☁️ Backup / Disk",
    ]
    if user.role == access.ROLE_ADMIN:
        tab_labels.append("⚙️ Innstillinger")
    tab_map = dict(zip(tab_labels, st.tabs(tab_labels)))
    tab_galleri = tab_map["🖼️ Galleri"]
    tab_admin = tab_map["🛠️ Galleri admin"]
    tab_registrer = tab_map["➕ Registrer Verk"]
    tab_rapport = tab_map["📊 Rapporter & Statistikk"]
    tab_backup = tab_map["☁️ Backup / Disk"]
    tab_innstillinger = tab_map.get("⚙️ Innstillinger")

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

    with tab_admin:
        galleri_admin.render_galleri_admin_tab(
            conn=conn,
            df=df_all,
            store=store,
            clear_cache=hent_data.clear,
            actor=user,
            directory=directory,
        )

    with tab_registrer:
        st.subheader("Registrer nytt kunstverk")
        if store is None or not store.ready:
            st.error(
                "Bildelager er ikke klart. Sjekk at `[connections.gsheets]` "
                "(service account) ligger i Streamlit Secrets."
            )
        else:
            st.caption("Bilder lagres i appens sky-lager. Egen Disk er valgfri backup.")

        with st.form("hoved_skjema", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                tittel = st.text_input("Tittel på verket")
                if user.role == access.ROLE_KUNSTNER:
                    kunstner = access.artist_display_name(
                        directory, user.artist_id, fallback=user.navn
                    )
                    chosen_artist_id = user.artist_id
                    st.text_input("Kunstner", value=kunstner, disabled=True)
                else:
                    artist_ids = access.artist_choice_ids(
                        directory, current=directory.default_artist_id
                    )
                    default_index = (
                        artist_ids.index(directory.default_artist_id)
                        if directory.default_artist_id in artist_ids
                        else 0
                    )
                    chosen_artist_id = st.selectbox(
                        "Kunstner",
                        options=artist_ids,
                        index=default_index,
                        format_func=lambda aid: access.artist_label(directory, aid),
                    )
                    kunstner = st.text_input(
                        "Visningsnavn",
                        value=access.artist_display_name(directory, chosen_artist_id),
                    )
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

            if st.form_submit_button("Lagre permanent i skyen"):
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
                                access.assign_artist(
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
                                    },
                                    actor=user,
                                    directory=directory,
                                    chosen_artist_id=chosen_artist_id,
                                )
                            )
                            ny_rad = pd.DataFrame([ny])
                            oppdatert = schema.ensure_schema(
                                pd.concat([df_all, ny_rad], ignore_index=True)
                            )
                            conn.update(data=oppdatert[schema.SCHEMA_COLUMNS])
                            hent_data.clear()
                            st.success(f"«{tittel}» er lagret.")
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
        if user.role == access.ROLE_ADMIN:
            st.info(
                f"App-lager nå: **{storage_status.backend}**"
                + (f" · mappe «{storage_status.folder_name}»" if storage_status.folder_name else "")
                + (" · varig" if storage_status.durable else " · ikke Cloud-varig")
            )
        else:
            st.caption(
                "Her kan du koble din egen Google Disk som ekstra kopi. "
                "Appen beholder bildene i sitt eget lager."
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

    if tab_innstillinger is not None:
        with tab_innstillinger:
            innstillinger.render_innstillinger_tab(
                secrets=st.secrets,
                conn=conn,
                df=df_all,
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

if sheets_ok:
    df = hent_data(conn)
else:
    df = schema.ensure_schema(None)

render_wordmark()
menu = st.radio(
    "Meny",
    options=["Startside", "Innlogging", "Kunstnere", "Galleri"],
    horizontal=True,
    label_visibility="visible",
)

if menu == "Startside":
    render_startside(df)
elif menu == "Innlogging":
    if not auth_gate.render_login_gate(st.secrets):
        st.stop()
    if not sheets_ok:
        auth_gate.render_user_chip()
        logged_in = auth_gate.current_user(st.secrets)
        role = access.role_label(logged_in.role) if logged_in else ""
        st.error(
            "Du er logget inn"
            + (f" som {role}" if role else "")
            + ", men Google Sheets er ikke tilkoblet. Registrering er derfor stengt."
        )
    else:
        render_artist_workspace(conn, store, storage_status, drive_service, backup_folder_id)
elif menu == "Kunstnere":
    render_kunstnere(df)
else:
    render_galleri_butikk(df)
