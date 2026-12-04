# Azure deploy (Container Apps via AZD)

Denne appen er nå klargjort for Azure med `azd`, Docker og Bicep.

## Forutsetninger

- Azure CLI (`az`)
- Azure Developer CLI (`azd`)
- Docker

## 1) Logg inn

```bash
az login
azd auth login
```

## 2) Initialiser miljø

Fra repo-roten:

```bash
azd init
azd env new prod
```

Sett ønsket region:

```bash
azd env set AZURE_LOCATION northeurope
```

## 3) Legg inn app-secrets i Container App

Denne appen bruker Streamlit secrets. Legg dem inn i Azure som environment variables
og map dem til runtime-oppsett (for eksempel ved startup-script eller filgenerering).

Minstekrav:
- Google Sheets service account settings (`connections.gsheets`)
- Eventuelle auth-verdier (`galleri.auth` / `auth`)
- Eventuelle OAuth-verdier (`galleri.oauth`)

## 4) Deploy

```bash
azd up
```

`azd` vil:
- provisjonere infrastruktur fra `infra/main.bicep`
- bygge container fra `Dockerfile`
- publisere appen til Azure Container Apps

## 5) Oppdateringer

Etter kodeendringer:

```bash
azd deploy
```

## Notater

- Lokal `.streamlit/secrets.toml` committes ikke.
- Azure-oppsettet her påvirker ikke Streamlit Cloud-oppsettet; begge kan brukes parallelt.
