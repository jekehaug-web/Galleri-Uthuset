# Galleri Uthuset

Streamlit-app for verk, salg og statistikk — Google Sheets for metadata, app-eiet Drive (service account) for bilder.

**Fase 1:** én kunstner i bruk, men modellen er klar for flere (`artist_id` og roller). Pålogging med **passord og/eller Google**, begrenset av `allowed_emails`. Roller: **administrator** (ser alt), **kunstner** (bare egen `artist_id`), **besøkende** (ingen konto). Brukere ligger i secrets, ikke i regnearket. **Import krever ikke** kunstnerens egen Disk: bilder lagres i appens sky-mappe via service account (samme som Sheets). Egen Disk under **Backup / Disk** er valgfri backup (OAuth). Primær admin-flate: **Galleri admin**. Bakgrunn settes under **Innstillinger** (bare administrator).

## Mobil

Se [MOBIL.md](MOBIL.md) og [DEPLOY-STREAMLIT.md](DEPLOY-STREAMLIT.md).

## Lokal kjøring

```bash
pip install -r requirements.txt
python scripts/setup-streamlit-secrets.py   # Sheets + ev. gammel Drive-mappe
# Legg til brukere, allowed_emails og/eller [auth] — se under
streamlit run app.py
```

Deretter: **Innlogging** → logg inn som kunstner eller administrator → importer via **Galleri admin**. Valgfritt: **Backup / Disk**-veiviseren.

## Pålogging og roller

Mal: [`.streamlit/secrets-paalogging.eksempel.toml`](.streamlit/secrets-paalogging.eksempel.toml) (norsk, felt for felt) og [`.streamlit/secrets.toml.example`](.streamlit/secrets.toml.example).

Brukere og roller ligger i secrets (`[[galleri.users]]`), ikke i et Users-ark. Passordhash skal ikke ligge i Google Sheets, og porten skal virke selv om arket er nede. Samme sjekker kan senere flyttes til et ark eller en database.

| Nøkkel | Betydning |
|---|---|
| `[galleri.auth] allowed_emails` | E-poster som får logge inn (både passord og Google) |
| `[[galleri.users]]` | `email`, `rolle` (`admin` eller `kunstner`), `artist_id`, `navn`, `password_hash`, `aktiv` |
| `[galleri] default_artist_id` | Standardkunstner i piloten (`hanne`). Bare config |
| `[galleri.artists.<id>]` | Visningsnavn for en `artist_id` |
| `[auth]` | Google OIDC: `client_id`, `client_secret`, `cookie_secret`, `redirect_uri` (`…/oauth2callback`), `server_metadata_url` |

Hash (aldri klartekst, aldri i git):

```bash
python scripts/hash_password.py
```

Johnny er administrator og må sette **sin egen** e-post i både `allowed_emails` og en `rolle = "admin"`-bruker. Kunstneren i piloten er `jensenham@gmail.com` med `artist_id = "hanne"`. Besøkende logger ikke inn.

`require = false` åpner ikke registrering. Uten konfigurert metode viser **Innlogging** et oppsettsbanner, og redigering er stengt.

Tester for roller og tilgang:

```bash
python -m unittest discover -s tests -t .
```

Alternativ CLI-innlogging etter at `[galleri.oauth]` ligger i secrets:

```bash
python scripts/drive_oauth_connect.py
```

## Streamlit Cloud

Repo: `jekehaug-web/Galleri-Uthuset`  
Deploy-guide: [DEPLOY-STREAMLIT.md](DEPLOY-STREAMLIT.md) (inkl. **pålogging-secrets**).

Etter lokal OAuth: lim inn `client_id`, `client_secret`, `refresh_token` og `drive_folder_id` i Cloud Secrets (veiviseren viser ferdig TOML). For login: `allowed_emails`, `[[galleri.users]]` med bcrypt-hash, og/eller `[auth]` med `/oauth2callback`.

## Azure (Container Apps)

Azure-klargjøring med `azd`/Docker/Bicep er lagt til.
Se [AZURE-DEPLOY.md](AZURE-DEPLOY.md).

## Hemmeligheter (ikke commit)

| Fil | Innhold |
|-----|---------|
| `.streamlit/secrets.toml` | Sheets SA + OAuth + brukere/roller (`[[galleri.users]]`, `[galleri.auth]`, `[auth]`) |
| `.streamlit/drive_token.json` | OAuth access/refresh (lokalt) |
| `.streamlit/galleri_local.toml` | Valgt mappe, e-post, sist backup, bakgrunnsvalg |
