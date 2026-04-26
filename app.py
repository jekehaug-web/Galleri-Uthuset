import streamlit as st
import datetime
import pandas as pd

# --- KONFIGURASJON ---
st.set_page_config(page_title="Galleri Uthuset", page_icon="🎨", layout="centered")

# Overskrift
st.markdown("<h1 style='text-align: center; color: #4A4A4A;'>🎨 Galleri Uthuset</h1>", unsafe_allow_html=True)
st.markdown("<p style='text-align: center; font-style: italic;'>Hannes digitale kunstarkiv</p>", unsafe_allow_html=True)

# Initialisering av data (Vi kan koble til database/Excel senere)
if "galleri_data" not in st.session_state:
    st.session_state.galleri_data = []

# --- HOVEDMENY ---
tab1, tab2, tab3 = st.tabs(["🖼️ Galleri", "➕ Registrer Verk", "👥 Kunder & Salg"])

# --- TAB 1: GALLERIET ---
with tab1:
    if not st.session_state.galleri_data:
        st.info("Galleri Uthuset er foreløpig tomt.")
    else:
        for verk in st.session_state.galleri_data:
            with st.container(border=True):
                col1, col2 = st.columns([1, 1.5])
                with col1:
                    if verk["Bilde"]:
                        st.image(verk["Bilde"], use_container_width=True)
                with col2:
                    st.subheader(verk["Tittel"])
                    st.write(f"**Pris:** {verk['Pris']},-")
                    st.write(f"**Status:** {verk['Status']}")
                    if verk.get("Kjøper"):
                        st.write(f"**Eies av:** {verk['Kjøper']}")

# --- TAB 2: REGISTRERING (Mobilvennlig) ---
with tab2:
    st.subheader("Registrer nytt maleri")
    with st.form("nytt_verk_form", clear_on_submit=True):
        bilde_fil = st.camera_input("Ta bilde av verket")
        tittel = st.text_input("Tittel")
        pris = st.number_input("Pris (NOK)", min_value=0, step=100)
        status = st.selectbox("Status", ["Til salgs", "Solgt", "Privat eie"])
        kjøper = st.text_input("Kjøper")
        
        if st.form_submit_button("Lagre i Galleri Uthuset", use_container_width=True):
            if tittel:
                nytt_verk = {
                    "Tittel": tittel, "Pris": pris, "Status": status, 
                    "Kjøper": kjøper, "Bilde": bilde_fil, "Dato": datetime.date.today()
                }
                st.session_state.galleri_data.append(nytt_verk)
                st.success(f"'{tittel}' er lagret!")

# --- TAB 3: KUNDER OG SALG ---
with tab3:
    st.subheader("Salgsoversikt")
    if st.session_state.galleri_data:
        df = pd.DataFrame(st.session_state.galleri_data)
        st.dataframe(df[df["Status"] == "Solgt"][["Dato", "Tittel", "Kjøper", "Pris"]], use_container_width=True)