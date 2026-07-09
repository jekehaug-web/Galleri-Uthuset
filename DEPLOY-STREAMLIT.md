# Deploy Galleri Uthuset på Streamlit Cloud

## 1. Forbered secrets (én gang)

Fra prosjektmappen:

```powershell
cd "C:\Users\Johnn\OneDrive\Documents\Utviklingsprosjekter\Galleri_Uthuset"
python scripts/setup-streamlit-secrets.py
```

Dette lager:
- `.streamlit/secrets.toml` (lokal kjøring)
- `.streamlit/secrets-for-streamlit-cloud.toml` (kopier innholdet til sky)

Regneark: **Galleri_Uthuset_DB**  
`https://docs.google.com/spreadsheets/d/17yjqWWSWFzdAUAo5Aidk-EqA6q9t6oMymglEOiVCIK0/edit`

Service account `galleri-app@galleriuthuset.iam.gserviceaccount.com` må ha **Editor** på arket og **Skrive** til Drive-mappen.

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
| Spreadsheet must be specified | Secrets mangler `spreadsheet = "https://..."` under `[connections.gsheets]` |
| Permission denied | Del arket og Drive-mappen med service account-e-posten |
| Tomt galleri | Sjekk at arket har riktige kolonner og data |
