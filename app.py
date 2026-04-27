import streamlit as st
from streamlit_gsheets import GSheetsConnection
import pandas as pd
import datetime
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload
from google.oauth2 import service_account
import io

# --- KONFIGURASJON ---
st.set_page_config(page_title="Galleri Uthuset", page_icon="🎨", layout="wide")

# Hent Google-nøkler fra Streamlit Secrets
try:
    creds_info = st.secrets["connections"]["gsheets"]
    creds = service_account.Credentials.from_service_account_info(creds_info)
    drive_service = build('drive', 'v3', credentials=creds)
except Exception as e:
    st.error(f"Tilkoblingsfeil: Fant ikke nøklene i Streamlit Secrets. Sjekk oppsettet ditt. ({e})")

# DIN DRIVE FOLDER ID (Lagt inn permanent):
FOLDER_ID = "1jeRkZ9vFOAJs3CtJkdXM3J9hlwQtxudJ" 

conn = st.connection("gsheets", type=GSheetsConnection)

def last_opp_bilde(bilde_data, filnavn):
    file_metadata = {'name': filnavn, 'parents': [FOLDER_ID]}
    media = MediaIoBaseUpload(io.BytesIO(bilde_data), mimetype='image/png')
    file = drive_service.files().create(body=file_metadata, media_body=media, fields='id').execute()
    return file.get('id')

def hent_data():
    try:
        # Henter data fra Google Sheets og tvinger oppdatering (ttl=0)
        return conn.read(ttl="0")
    except:
        # Lager tom tabell hvis Sheets-arket er helt nytt
        return pd.DataFrame(columns=["Dato_Opprettet", "Tittel", "Pris", "Status", "Kjøper", "Bilde_ID", "Notater"])

df = hent_data()

tab1, tab2, tab3 = st.tabs(["🖼️ Galleri", "➕ Registrer Verk", "📊 Rapporter & Statistikk"])

# --- TAB 1: GALLERI (Visning) ---
with tab1:
    st.subheader("Utstilling")
    if not df.empty:
        cols = st.columns(3)
        for index, row in df.iterrows():
            with cols[index % 3]:
                if pd.notna(row.get('Bilde_ID')) and row['Bilde_ID'] != "":
                    # Henter forhåndsvisning direkte fra Google Drive
                    url = f"https://drive.google.com/thumbnail?id={row['Bilde_ID']}&sz=w600"
                    st.image(url, caption=f"{row['Tittel']} - {row['Pris']},-")
                else:
                    st.info(f"Mangler bilde for '{row['Tittel']}'")
                
                with st.expander("Se detaljer"):
                    st.write(f"**Status:** {row['Status']}")
                    if row['Status'] == "Solgt":
                        st.write(f"**Kjøper:** {row['Kjøper']}")
                    st.write(f"**Notater:** {row['Notater']}")
                st.divider()
    else:
        st.info("Galleriet er tomt. Gå til 'Registrer Verk' for å legge inn det første maleriet!")

# --- TAB 2: REGISTRERING (Inndata) ---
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
            bilde_fil = st.file_uploader("Eller velg fil", type=['png', 'jpg', 'jpeg'])
            
            valgt_bilde = bilde_kamera if bilde_kamera else bilde_fil
        
        kjøper = st.text_input("Kjøper (hvis solgt)")
        notater = st.text_area("Beskrivelse / Teknikk")
        
        if st.form_submit_button("Lagre permanent i skyen"):
            if tittel and valgt_bilde:
                try:
                    with st.spinner("Laster opp bilde og oppdaterer database..."):
                        # 1. Last opp bilde til Drive
                        filnavn = f"{tittel}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                        bilde_id = last_opp_bilde(valgt_bilde.getvalue(), filnavn)
                        
                        # 2. Opprett ny rad for Google Sheets
                        ny_rad = pd.DataFrame([{
                            "Dato_Opprettet": dato_opprettet.strftime("%Y-%m-%d"),
                            "Tittel": tittel,
                            "Pris": pris,
                            "Status": status,
                            "Kjøper": kjøper,
                            "Bilde_ID": bilde_id,
                            "Notater": notater
                        }])
                        
                        # 3. Send til Google Sheets
                        oppdatert_df = pd.concat([df, ny_rad], ignore_index=True)
                        conn.update(data=oppdatert_df)
                        
                        st.success(f"Suksess! '{tittel}' er lagret og bildet ligger trygt i Google Drive.")
                        st.cache_data.clear()
                except Exception as err:
                    st.error(f"Kunne ikke lagre: {err}")
            else:
                st.warning("Vennligst fyll ut både tittel og legg ved et bilde.")

# --- TAB 3: RAPPORTER ---
with tab3:
    st.header("Oversikt")
    if not df.empty:
        st.metric("Total verdi i galleriet", f"{df['Pris'].sum():.,}- NOK")
        st.dataframe(df, use_container_width=True)
    else:
        st.info("Ingen data å vise.")