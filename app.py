import datetime
import io

import pandas as pd
import streamlit as st
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload
from streamlit_gsheets import GSheetsConnection

st.set_page_config(page_title="Galleri Uthuset", page_icon="🎨", layout="wide")

DEFAULT_FOLDER_ID = "1jeRkZ9vFOAJs3CtJkdXM3J9hlwQtxudJ"


@st.cache_resource
def get_drive_service():
    creds_info = st.secrets["connections"]["gsheets"]
    creds = service_account.Credentials.from_service_account_info(creds_info)
    return build("drive", "v3", credentials=creds)


def get_folder_id() -> str:
    try:
        return st.secrets["galleri"]["drive_folder_id"]
    except Exception:
        return DEFAULT_FOLDER_ID


def get_connection():
    return st.connection("gsheets", type=GSheetsConnection)


def last_opp_bilde(drive_service, folder_id: str, bilde_data: bytes, filnavn: str) -> str:
    file_metadata = {"name": filnavn, "parents": [folder_id]}
    media = MediaIoBaseUpload(io.BytesIO(bilde_data), mimetype="image/png")
    file = (
        drive_service.files()
        .create(body=file_metadata, media_body=media, fields="id")
        .execute()
    )
    return file.get("id")


@st.cache_data(ttl=30)
def hent_data(_conn):
    try:
        return _conn.read(ttl=0)
    except Exception:
        return pd.DataFrame(
            columns=[
                "Dato_Opprettet",
                "Tittel",
                "Pris",
                "Status",
                "Kjøper",
                "Bilde_ID",
                "Notater",
            ],
        )


try:
    drive_service = get_drive_service()
    folder_id = get_folder_id()
    conn = get_connection()
except Exception as error:
    st.error("Kunne ikke koble til Google. Sjekk Streamlit Secrets.")
    st.caption(str(error))
    st.info(
        "Lokalt: kjør `python scripts/setup-streamlit-secrets.py`. "
        "Sky: lim inn secrets fra `.streamlit/secrets-for-streamlit-cloud.toml` i Streamlit Cloud."
    )
    st.stop()

df = hent_data(conn)

tab1, tab2, tab3 = st.tabs(["🖼️ Galleri", "➕ Registrer Verk", "📊 Rapporter & Statistikk"])

with tab1:
    st.subheader("Utstilling")
    if df.empty:
        st.info("Galleriet er tomt. Gå til «Registrer Verk» for å legge inn det første maleriet!")
    else:
        cols = st.columns(3)
        for index, row in df.iterrows():
            with cols[index % 3]:
                bilde_id = row.get("Bilde_ID")
                if pd.notna(bilde_id) and bilde_id != "":
                    url = f"https://drive.google.com/thumbnail?id={bilde_id}&sz=w600"
                    st.image(url, caption=f"{row['Tittel']} - {row['Pris']},-")
                else:
                    st.info(f"Mangler bilde for «{row['Tittel']}»")

                with st.expander("Se detaljer"):
                    st.write(f"**Status:** {row['Status']}")
                    if row["Status"] == "Solgt":
                        st.write(f"**Kjøper:** {row['Kjøper']}")
                    st.write(f"**Notater:** {row['Notater']}")
                st.divider()

with tab2:
    st.subheader("Registrer nytt kunstverk")
    with st.form("hoved_skjema", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            tittel = st.text_input("Tittel på verket")
            pris = st.number_input("Pris (NOK)", min_value=0, step=100)
            status = st.selectbox("Status", ["Til salgs", "Solgt", "Privat eie"])
        with col2:
            dato_opprettet = st.date_input("Dato opprettet", datetime.date.today())
            st.write("Legg til bilde:")
            bilde_kamera = st.camera_input("Bruk kamera")
            bilde_fil = st.file_uploader("Eller velg fil", type=["png", "jpg", "jpeg"])
            valgt_bilde = bilde_kamera if bilde_kamera else bilde_fil

        kjøper = st.text_input("Kjøper (hvis solgt)")
        notater = st.text_area("Beskrivelse / Teknikk")

        if st.form_submit_button("Lagre permanent i skyen"):
            if not tittel or not valgt_bilde:
                st.warning("Fyll ut tittel og legg ved et bilde.")
            else:
                try:
                    with st.spinner("Laster opp bilde og oppdaterer database…"):
                        filnavn = (
                            f"{tittel}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                        )
                        bilde_id = last_opp_bilde(
                            drive_service,
                            folder_id,
                            valgt_bilde.getvalue(),
                            filnavn,
                        )
                        ny_rad = pd.DataFrame(
                            [
                                {
                                    "Dato_Opprettet": dato_opprettet.strftime("%Y-%m-%d"),
                                    "Tittel": tittel,
                                    "Pris": pris,
                                    "Status": status,
                                    "Kjøper": kjøper,
                                    "Bilde_ID": bilde_id,
                                    "Notater": notater,
                                },
                            ],
                        )
                        conn.update(data=pd.concat([df, ny_rad], ignore_index=True))
                        hent_data.clear()
                        st.success(f"«{tittel}» er lagret i Google Sheets og Drive.")
                except Exception as err:
                    st.error(f"Kunne ikke lagre: {err}")

with tab3:
    st.header("Oversikt")
    if df.empty:
        st.info("Ingen data å vise.")
    else:
        st.metric("Total verdi i galleriet", f"{df['Pris'].sum():.,}- NOK")
        st.dataframe(df, use_container_width=True)
