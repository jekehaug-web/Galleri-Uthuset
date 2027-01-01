# Galleri Uthuset

Streamlit-app for verk, salg og statistikk. Metadata i Google Sheets, bilder på Google Disk.

## Språk og UI
- Brukerflate, knapper og meldinger skal være på norsk.
- Hold det kunstnervennlige uttrykket i `ui_theme.py` og `.streamlit/config.toml` (oliven/blekk + oker).
- Ikke innfør `<meta refresh>` eller helsides reload for startside-rotasjon. Bruk eksisterende fragment i `app.py`.

## Hemmeligheter
- Commit aldri `.streamlit/secrets.toml`, tokens, OAuth-nøkler eller API-nøkler.
- Bruk `.streamlit/secrets.toml.example` og `.streamlit/secrets-paalogging.eksempel.toml` som mal.
- `[auth]` er Google-pålogging. `[galleri.oauth]` er Disk for bilder. Ikke bland de to.

## Data og arkiv
- Nye verk-felt legges bakerst i `SCHEMA_COLUMNS` i `galleri_schema.py`.
- Hold kunstnerarkiv atskilt. Se `kunstner_arkiv.py` og `tests/test_kunstner_arkiv.py`.
- Uten Disk-kobling skal bilder falle tilbake til lokal lagring, med tydelig melding.

## Endringer
- Kjør `python -m pytest tests/` etter endringer i lagring, skjema eller arkiv.
- Oppdater README eller deploy-guider når oppsett eller innlogging endres.
