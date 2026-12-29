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

### To ulike dører: Streamlit Cloud og appens egen innlogging

Streamlit Community Cloud kan kreve at du logger inn **hos Streamlit** før appen vises
(`share.streamlit.io` / app-innlogging). Det er plattformens egen dør,
atskilt fra appens passord og appens Google-knapp.

Appens egen innlogging ligger i **Kunstnerportalen**:
passord (`[galleri.auth]`) og/eller Google (`[auth]` + `st.login`).
Startside, Kunstnere og Galleri er uten den porten.

Hvis den offentlige URL-en stopper på Streamlit-innlogging, er Cloud-appen
satt som privat. Det er et eget steg før Kunstnerportalens passord- eller Google-valg.

### Pålogging (passord og/eller Google)

Når minst én metode er satt under secrets, kreves innlogging. Etter login åpnes **Galleri** (eget arkiv) først.

Google-knappen vises når `[auth]` har `client_id`, `client_secret`, `cookie_secret`
og `redirect_uri` som ender med `/oauth2callback`.
`server_metadata_url` kan utelates — appen bruker Googles faste adresse
`https://accounts.google.com/.well-known/openid-configuration`.
Hvis `[auth]` er påbegynt men noe mangler, viser Kunstnerportalen en norsk feil
i stedet for at knappen bare forsvinner. Uten `[auth]` og uten passord slås
innlogging ikke på.
`[galleri.oauth]` gjelder Disk. Google-pålogging bruker `[auth]`.
Disk-flyten kan gjenbruke `client_id`/`client_secret` fra `[auth]`, men
Disk-redirect er app-roten (med skråstrek), aldri `/oauth2callback`.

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

Merk: `[auth]` (app-pålogging) og `[galleri.oauth]` (Disk) er **to ulike** OAuth-bruksområder.
De kan dele samme `client_id`/`client_secret` hvis begge redirect-URI-ene er registrert.
Disk-innloggingen bytter `code` mot token med en gang Google sender deg tilbake,
også om du lander på startsiden. Etterpå åpnes Backup-veiviseren.

For Disk i Cloud Secrets holder det med:

```toml
[galleri.oauth]
client_id = "....apps.googleusercontent.com"
client_secret = "..."
redirect_uri = "https://DIN-APP.streamlit.app/"
# refresh_token = "..."   # etter første vellykkede Disk-innlogging
```

Hvis `[galleri.oauth]` mangler, men `[auth]` har samme Web-klient, gjenbruker
veiviseren de nøklene. Registrer likevel Disk-adressen (`https://DIN-APP.streamlit.app/`)
i Google Cloud.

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

### Primærlager for bilder (uten Hannes Disk)

Import trenger **ikke** OAuth til Hannes egen Disk. Primærlager er appens
Drive via **samme service account** som Sheets (`[connections.gsheets]`).

**Viktig:** Service accounts har **ingen lagringskvote på vanlig «Min disk»**.
Opplasting dit gir typisk `HttpError 403: Service Accounts do not have storage quota`.
Bruk **Shared Drive** (anbefalt) for varig app-lager:

1. Aktiver **Google Drive API** i Google Cloud-prosjektet til service account.
2. Opprett en **Shared Drive** (f.eks. «Galleri Uthuset App»).
3. Legg til service account-e-posten som **Content manager** (eller Manager) på Shared Drive.
4. (Valgfritt) opprett undermappe `Galleri Uthuset – App-lager` i Shared Drive.
5. Sett i Cloud Secrets:

```toml
[galleri]
shared_drive_id = "SHARED_DRIVE_ID"
# Valgfritt — mappe inne i Shared Drive (ellers oppretter appen mappen automatisk):
app_storage_folder_id = "MAPPE_ID"
app_storage_folder_name = "Galleri Uthuset – App-lager"
```

Shared Drive-ID finner du i URL når du åpner Shared Drive
(`https://drive.google.com/drive/folders/SHARED_DRIVE_ID`).

Uten Shared Drive faller appen tilbake til **lokalt lager**
(`.streamlit/media/` + `verk_local.json`) — greit lokalt, **ikke varig** på Streamlit Cloud.

**Backup / Disk**-veiviseren forblir valgfri: kopierer nye opplastinger til Hannes egen Disk når OAuth er koblet.

## Feilsøking

| Problem | Løsning |
|---------|---------|
| Error installing requirements | Sjekk at `requirements.txt` bruker PyPI-navnet `st-gsheets-connection` (ikke `streamlit-gsheets-connection`). Redeploy etter merge. |
| Spreadsheet must be specified | Secrets mangler `spreadsheet = "https://..."` under `[connections.gsheets]` |
| Permission denied (Sheets) | Del arket med service account-e-posten |
| Import feiler / tomt etter lagring | Primærlager = SA + **Shared Drive**. Aktiver Drive API; sett `galleri.shared_drive_id`; sjekk feilmeldingen øverst i appen |
| HttpError 403 storage quota (SA) | SA har ikke kvote på Min disk. Opprett Shared Drive, gi SA tilgang, sett `shared_drive_id` i Secrets. Evt. lokal fallback midlertidig |
| Ingen login-skjerm | Secrets mangler `[galleri.auth]` / `[auth]` — appen viser oppsettsbanner. Legg til passord eller Google-OIDC |
| Drive OAuth feiler | Sjekk at Disk-redirect er app-roten med skråstrek, ikke `/oauth2callback`; at Hanne er testbruker |
| Disk lander på startsiden etter Google | Oppdatert app bytter `code` tidlig. Start Disk-innlogging på nytt fra Backup hvis koden er brukt |
| Mangler refresh_token | Logg inn på nytt med `prompt=consent`, eller kjør `scripts/drive_oauth_connect.py` |
| Tomt galleri | Sjekk at arket har riktige kolonner og data; at import faktisk lagret rad + Bilde_ID |
| Google-login feiler / Authlib | `pip install 'streamlit[auth]'` (står i requirements); sjekk at redirect ender med `/oauth2callback` |
| Google-knapp mangler | Sjekk `client_id`, `client_secret`, `cookie_secret` og `redirect_uri` i `[auth]`. `server_metadata_url` er valgfri. Se feilen i Kunstnerportalen |
| Feil passord / ingen login | Sjekk `[galleri.auth]` i Cloud Secrets; `require = false` midlertidig ved feilsøking |
| Bakgrunn huskes ikke i Cloud | Opprett arket `Innstillinger` (Nøkkel/Verdi) i samme Google-regneark |
