# Deploy Galleri Uthuset på Streamlit Cloud

## 1. Forbered secrets (én gang)

Fra prosjektmappen:

```powershell
cd C:\Users\Johnn\Projects\galleri-uthuset
python scripts/setup-streamlit-secrets.py
```

Dette lager:
- `.streamlit/secrets.toml` (lokal kjøring)
- `.streamlit/secrets-for-streamlit-cloud.toml` (kopier innholdet til sky)

Regneark: **Galleri_Uthuset_DB**  
`https://docs.google.com/spreadsheets/d/17yjqWWSWFzdAUAo5Aidk-EqA6q9t6oMymglEOiVCIK0/edit`

Service account `galleri-app@galleriuthuset.iam.gserviceaccount.com` må ha **Editor** på arket.

For **Hannes egen Disk** (anbefalt): fullfør OAuth-veiviseren lokalt (fane **Backup / Disk**), deretter legg til i Cloud Secrets:

```toml
[galleri.oauth]
client_id = "....apps.googleusercontent.com"
client_secret = "..."
refresh_token = "..."
redirect_uri = "https://DIN-APP.streamlit.app/"

[galleri]
drive_folder_id = "MAPPE_ID_FRA_VEIVISER"
drive_folder_name = "Bildearkiv – Galleri Uthuset"
drive_mode = "oauth"
```

I Google Cloud: legg Cloud-URL-en som autorisert omdirigerings-URI på OAuth-klienten.

## 2. Deploy på Streamlit Cloud

1. Gå til [share.streamlit.io](https://share.streamlit.io)
2. Logg inn med GitHub
3. **New app** → Repository: `jekehaug-web/Galleri-Uthuset`
4. Main file: `app.py`
5. **Advanced settings** → **Secrets** → lim inn hele innholdet fra  
   `.streamlit/secrets-for-streamlit-cloud.toml`
6. **Deploy**

App-URL blir typisk: `https://galleri-uthuset.streamlit.app/`  
(eksakt navn vises etter deploy)

## 3. Oppdater mobil-hub

Etter deploy, endre Galleri-lenken i `C:\Users\Johnn\Projects\mobil-hub\index.html`, deretter:

```bash
cd C:\Users\Johnn\Projects\privatlaerer
npm run deploy:hub
```

## 4. Test lokalt

```powershell
pip install -r requirements.txt
streamlit run app.py
```

## Feilsøking

| Problem | Løsning |
|---------|---------|
| Error installing requirements | Sjekk at `requirements.txt` bruker PyPI-navnet `st-gsheets-connection` (ikke `streamlit-gsheets-connection`). Redeploy etter merge. |
| Spreadsheet must be specified | Secrets mangler `spreadsheet = "https://..."` under `[connections.gsheets]` |
| Permission denied (Sheets) | Del arket med service account-e-posten |
| Drive OAuth feiler | Sjekk at redirect URI matcher Cloud/lokal URL; at Hanne er testbruker på samtykkeskjermen |
| Mangler refresh_token | Logg inn på nytt med `prompt=consent`, eller kjør `scripts/drive_oauth_connect.py` |
| Tomt galleri | Sjekk at arket har riktige kolonner og data |
