# Galleri Uthuset — mobil

## Bruke appen

**Streamlit Cloud:** https://galleri-uthuset.streamlit.app/  
*(Aktiveres etter deploy — se [DEPLOY-STREAMLIT.md](DEPLOY-STREAMLIT.md))*

### Første gangs deploy

1. `python scripts/setup-streamlit-secrets.py`
2. [share.streamlit.io](https://share.streamlit.io) → New app → `jekehaug-web/Galleri-Uthuset`
3. Lim secrets fra `.streamlit/secrets-for-streamlit-cloud.toml`
4. Oppdater mobil-hub med app-URL → `npm run deploy:hub` i Privatlærer

## Utvikling fra telefon

- **Cursor Agents:** [cursor.com/agents](https://cursor.com/agents) → `Galleri-Uthuset`
- **Endringer i app.py:** push til GitHub → Streamlit redeployer automatisk

## Felles prosjektside

https://polite-coast-08bc95303.7.azurestaticapps.net/prosjekter/

**Mappe:** `C:\Users\Johnn\Projects\galleri-uthuset` — se [WORKFLOW.md](../WORKFLOW.md).
