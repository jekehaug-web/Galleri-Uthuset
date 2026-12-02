# Galleri Uthuset

Streamlit-app for verk, salg og statistikk — Google Sheets for metadata, Google Drive for bilder.

**Steg 1 (bildearkiv):** Hanne kobler *sin egen* Google Disk via veiviseren under fanen **Backup / Disk** (OAuth). Sheets kan fortsatt bruke service account.

## Mobil

Se [MOBIL.md](MOBIL.md) og [DEPLOY-STREAMLIT.md](DEPLOY-STREAMLIT.md).

## Lokal kjøring

```bash
pip install -r requirements.txt
python scripts/setup-streamlit-secrets.py   # Sheets + ev. gammel Drive-mappe
streamlit run app.py
```

Deretter: åpne **Backup / Disk**, følg veiviseren (Google Cloud OAuth én gang → logg inn → velg/lag mappe).

Alternativ CLI-innlogging etter at `[galleri.oauth]` ligger i secrets:

```bash
python scripts/drive_oauth_connect.py
```

## Streamlit Cloud

Repo: `jekehaug-web/Galleri-Uthuset`  
Deploy-guide: [DEPLOY-STREAMLIT.md](DEPLOY-STREAMLIT.md)

Etter lokal OAuth: lim inn `client_id`, `client_secret`, `refresh_token` og `drive_folder_id` i Cloud Secrets (veiviseren viser ferdig TOML).

## Hemmeligheter (ikke commit)

| Fil | Innhold |
|-----|---------|
| `.streamlit/secrets.toml` | Sheets SA + OAuth client |
| `.streamlit/drive_token.json` | OAuth access/refresh (lokalt) |
| `.streamlit/galleri_local.toml` | Valgt mappe, e-post, sist backup |
