# Galleri Uthuset

Streamlit-app for verk, salg og statistikk — Google Sheets for metadata, Google Disk for bilder.

**Steg 1 (bildearkiv):** Hanne-first. Pålogging i Kunstnerportalen (passord og/eller Google) → deretter **eget galleri**. Etter innlogging kan nåværende bruker åpne det eksisterende arkivet, eller en ny kunstner kan registrere seg med navn og e-post og få et eget, atskilt arkiv. Google-knappen vises når Streamlit `[auth]` har klient, cookie og `/oauth2callback`. `server_metadata_url` kan utelates. Disk-kobling `[galleri.oauth]` er en egen OAuth-bruk med redirect til app-roten. Streamlit Cloud kan i tillegg kreve plattformens egen innlogging før appen vises. **Til produksjonsversjonen er klar** lagres opplastede bilder på kunstnerens egen Google Disk når Disk er koblet under fanen **Disk**. Hvis Disk ikke er koblet, viser appen en tydelig melding og lagrer lokalt som reserve. Primær admin-flate: **Galleri admin** (import via fil/kamera + rediger metadata). Verk kan samles i **serier**, merkes med **egne stikkord** og **arbeidsstatus** (Ny, Under arbeid, Ferdig, Arkivert), og få **historikk** for solgt, gave og kastet. Bakgrunn settes under **Innstillinger** (arkiv / Lorem Picsum / opplasting). Uten Sheets-secrets lagres verk lokalt i `.streamlit/verk_local.json`.

## Mobil

Se [MOBIL.md](MOBIL.md) og [DEPLOY-STREAMLIT.md](DEPLOY-STREAMLIT.md).

## Lokal kjøring

```bash
pip install -r requirements.txt
python scripts/setup-streamlit-secrets.py   # Sheets + ev. gammel Drive-mappe
# Legg til [galleri.auth] og/eller [auth] — se .streamlit/secrets.toml.example
streamlit run app.py
```

Deretter: logg inn (krever auth-secrets) → velg eller registrer arkiv → koble **Disk** → importer via **Galleri admin**. Uten Disk-kobling lagres bilder lokalt som reserve.

Alternativ CLI-innlogging etter at `[galleri.oauth]` ligger i secrets:

```bash
python scripts/drive_oauth_connect.py
```

## Streamlit Cloud

Repo: `jekehaug-web/Galleri-Uthuset`  
Deploy-guide: [DEPLOY-STREAMLIT.md](DEPLOY-STREAMLIT.md) (inkl. **pålogging-secrets**).

Etter lokal OAuth: lim inn `client_id`, `client_secret`, `refresh_token` og `drive_folder_id` i Cloud Secrets (veiviseren viser ferdig TOML). For login: `[galleri.auth]` og/eller `[auth]` med `/oauth2callback`.

## Azure (Container Apps)

Azure-klargjøring med `azd`/Docker/Bicep er lagt til.
Se [AZURE-DEPLOY.md](AZURE-DEPLOY.md).

## Hemmeligheter (ikke commit)

| Fil | Innhold |
|-----|---------|
| `.streamlit/secrets.toml` | Sheets SA + OAuth + login (`[galleri.auth]` / `[auth]`) |
| `.streamlit/drive_token.json` | OAuth access/refresh (lokalt) |
| `.streamlit/galleri_local.toml` | Valgt mappe, e-post, sist backup, bakgrunnsvalg |
