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

### Pålogging (passord og/eller Google)

Når minst én metode er satt under secrets, kreves innlogging. Etter login åpnes **Galleri** (eget arkiv) først.

**A) Passord** — legg til:

```toml
[galleri.auth]
password = "et-sterkt-passord-kun-i-secrets"
# Valgfritt: begrens Google-kontoer (hvis Google også er på)
# allowed_emails = ["hanne@example.com"]
```

Alternativt lagre SHA-256 i stedet for klartekst:

```bash
python -c "import hashlib; print(hashlib.sha256(b'DITT_PASSORD').hexdigest())"
```

```toml
[galleri.auth]
password_hash = "hex-fra-kommandoen-over"
```

**B) Google-innlogging (Streamlit OIDC / `st.login`)** — egen OAuth-klient eller samme Web-klient med ekstra redirect:

1. Google Cloud Console → APIs & Services → Credentials → OAuth 2.0 Client (Web application)
2. Authorized redirect URIs (begge trengs hvis du også bruker Drive-veiviseren):
   - `https://DIN-APP.streamlit.app/oauth2callback` ← **pålogging**
   - `https://DIN-APP.streamlit.app/` ← Drive-veiviser (galleri.oauth)
   - Lokalt: `http://localhost:8501/oauth2callback` og `http://localhost:8501/`
3. Generer `cookie_secret`: `python -c "import secrets; print(secrets.token_hex(32))"`
4. Lim inn i Cloud Secrets:

```toml
[auth]
redirect_uri = "https://DIN-APP.streamlit.app/oauth2callback"
cookie_secret = "lim-inn-token_hex-her"
client_id = "....apps.googleusercontent.com"
client_secret = "..."
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
```

Merk: `[auth]` (app-pålogging) og `[galleri.oauth]` (Drive-backup) er **to ulike** OAuth-bruksområder. De kan dele samme `client_id`/`client_secret` hvis begge redirect-URI-ene er registrert.

Midlertidig åpne appen uten login: `[galleri.auth] require = false`.

### Bakgrunn (Innstillinger)

I appen: fane **Innstillinger** → bakgrunn fra arkiv, **Lorem Picsum** (picsum.photos, gratis uten API-nøkkel), eller opplastet bilde. For varig lagring i Cloud: opprett et ark/fane `Innstillinger` i regnearket (kolonner `Nøkkel` / `Verdi`); appen synker dit. Lokalt brukes `.streamlit/galleri_local.toml` (gitignorert).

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
| Google-login feiler / Authlib | `pip install 'streamlit[auth]'` (står i requirements); sjekk at redirect ender med `/oauth2callback` |
| Feil passord / ingen login | Sjekk `[galleri.auth]` i Cloud Secrets; `require = false` midlertidig ved feilsøking |
| Bakgrunn huskes ikke i Cloud | Opprett arket `Innstillinger` (Nøkkel/Verdi) i samme Google-regneark |
