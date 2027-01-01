# Cline som tillegg

Cline er en kodeagent som kjører inne i editoren (Cursor, VS Code og lignende). Prosjektet anbefaler tillegget, og Cline leser reglene i `.clinerules/`.

Tilleggs-ID: `saoudrizwan.claude-dev`  
Utgiver: Cline (cline.bot)

## 1. Installer tillegget

1. Åpne prosjektmappen i Cursor eller VS Code.
2. Åpne Extensions med `Ctrl+Shift+X` (Windows) eller `Cmd+Shift+X` (macOS).
3. Søk etter **Cline**.
4. Installer utvidelsen fra utgiveren **Cline**. Hopp over kopier fra andre utgivere.
5. Hvis editoren spør om anbefalte tillegg for denne mappen, godta Cline.

I Codespaces / devcontainer installeres Cline automatisk fra `.devcontainer/devcontainer.json`.

Fra kommandolinjen i VS Code:

```bash
code --install-extension saoudrizwan.claude-dev
```

I Cursor: bruk Extensions-panelet. Cursor henter tillegget fra Open VSX.

## 2. Åpne Cline

Klikk Cline-ikonet i sidemenyen. Hvis ikonet mangler: `Ctrl+Shift+P` / `Cmd+Shift+P` → **Cline: Open In New Tab**.

## 3. Koble til en modell

Nye Cline-kontoer kan ikke opprettes. Cline-kreditter og ClinePass virker til **15. januar 2027**. Deretter må Cline bruke en egen modelltilbyder.

Velkomstskjermen kan fortsatt vise **Sign in with Cline**, **ClinePass** eller lignende. Hopp over disse hvis du ikke allerede har en Cline-konto.

Anbefalt første oppsett:

1. Klikk tannhjulet i Cline-panelet.
2. Sett **API Provider** til **OpenRouter**.
3. Lim inn en OpenRouter-nøkkel, eller bruk **Get OpenRouter API Key**.
4. Velg modell `openrouter/free` hvis du vil starte uten betalte kreditter.
5. Send en kort melding, for eksempel: `Si hei og bekreft at du ser Galleri Uthuset.`

Har du allerede nøkkel fra Anthropic, OpenAI, Google Gemini eller en annen støttet tilbyder, velg den tilbyderen og lim inn nøkkelen.

Lokal modell (Ollama / LM Studio) krever ingen nøkkel, men maskinen må ha nok minne.

Lim aldri API-nøkler inn i repoet, README eller Streamlit-secrets.

## 4. Første oppgave i dette prosjektet

Bruk **Plan**-modus først, se over planen, og bytt til **Act** når den ser riktig ut.

Eksempel:

```text
Les README.md og app.py. Forklar kort hvordan innlogging og Disk-kobling henger sammen. Ikke endre filer.
```

Cline spør før den endrer filer eller kjører kommandoer. Godkjenn bare det du vil ha.

## Prosjektregler

Cline følger `.clinerules/01-galleri-uthuset.md`. Du kan slå regler av og på med regel-ikonet i Cline-panelet.
