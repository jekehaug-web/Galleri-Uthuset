# Galleri Uthuset

Streamlit-app for verk, salg og statistikk — Google Sheets for metadata, app-eiet Drive (service account) for bilder.

**Steg 1 (bildearkiv):** Hanne-first. Pålogging (passord og/eller Google) → **eget galleri** først. **Import krever ikke** Hannes egen Disk: bilder lagres i appens sky-mappe via service account (samme som Sheets). Egen Disk under **Backup / Disk** er valgfri backup (OAuth). Primær admin-flate: **Galleri admin** (import via fil/kamera + rediger metadata). Bakgrunn settes under **Innstillinger** (arkiv / Lorem Picsum / opplasting).

## Mobil

Se [MOBIL.md](MOBIL.md) og [DEPLOY-STREAMLIT.md](DEPLOY-STREAMLIT.md).

## Lokal kjøring

```bash
pip install -r requirements.txt
python scripts/setup-streamlit-secrets.py   # Sheets + ev. gammel Drive-mappe
# Legg til [galleri.auth] og/eller [auth] — se .streamlit/secrets.toml.example
streamlit run app.py
```

Deretter: logg inn (krever auth-secrets) → importer via **Galleri admin**. Valgfritt: **Backup / Disk**-veiviseren for Hannes egen Disk.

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
