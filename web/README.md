# Galleri Uthuset — Next.js

Dette er den nye webappen i `web/`. Streamlit-piloten i repo-roten er urørt og kjører videre som i dag.

Appen er privat: ingen offentlige gallerisider i steg 0–4. Innlogging kreves, og bare e-poster på allow-listen (eller brukere lagt inn av administrator) slipper inn.

## Hva som er med nå

- **Steg 0:** Next.js (App Router) + TypeScript, Prisma mot PostgreSQL, Docker Compose, lyst og enkelt tema, helseside.
- **Steg 1:** Innlogging med Google og e-post/passord, roller `admin` og `artist`, kunstner ser bare eget `artist_id`, enkel brukerside for administrator.
- **Steg 2:** Registrere verk fra mobilkamera eller fil, flere bilder, hovedbilde, liste og detaljside.
- **Steg 3:** Redigere alle felt, legge til, fjerne, sortere og erstatte bilder. Sletting krever bekreftelse og er myk (`deleted_at`).
- **Steg 4:** Rask status og synlighet, salgsdato og valgfri kjøper når status blir solgt, serier, stikkord med autofullfør, filter og søk, og historikk med gammel og ny verdi.

## Lokal kjøring

1. Start PostgreSQL:

```bash
cd web
docker compose up -d
```

2. Kopier miljøvariabler og fyll inn egne verdier (ikke commit `.env`):

```bash
cp .env.example .env
```

Sett minst:

- `DATABASE_URL` — for Docker Compose: `postgresql://galleri:galleri@localhost:5432/galleri_uthuset`
- `AUTH_SECRET` — tilfeldig streng, f.eks. `openssl rand -base64 32`
- `AUTH_URL` — `http://localhost:3000`
- `ALLOWED_EMAILS` — kommaseparerte e-poster som får logge inn
- `SEED_ADMIN_EMAIL`, `SEED_ARTIST_EMAIL`, `SEED_ARTIST_NAME`
- `SEED_ADMIN_PASSWORD` og `SEED_ARTIST_PASSWORD` hvis du vil logge inn med passord
- `STORAGE_DRIVER=local` og `LOCAL_STORAGE_PATH=./data/uploads`

Google-innlogging krever `AUTH_GOOGLE_ID` og `AUTH_GOOGLE_SECRET`. Redirect-URI: `http://localhost:3000/api/auth/callback/google`.

Azure Blob (valgfritt, ellers lokal disk):

- `STORAGE_DRIVER=azure`
- `AZURE_STORAGE_CONNECTION_STRING`
- `AZURE_STORAGE_CONTAINER`

3. Installer, migrer og seed:

```bash
npm install
npx prisma migrate dev
npx prisma db seed
npm run dev
```

Åpne [http://localhost:3000](http://localhost:3000). Helsesjekk: [http://localhost:3000/helse](http://localhost:3000/helse).

## Nyttige kommandoer

```bash
npm run lint
npm run typecheck
npm test
npm run build
```

## Roller og data

- `admin` ser alle kunstnere og kan legge til brukere.
- `artist` ser og registrerer bare verk med eget `artist_id`.
- Alle domenetabeller har `artist_id`, slik at flere kunstnere kan dele samme installasjon senere.

Ark-kolonnene fra piloten er kartlagt slik: Dato opprettet → `created_at`, Tittel → `title`, Pris → `price`, Status → `status`, Kjøper → `buyer`, Dato solgt → `sold_at`, Notater → `notes`. Bilder lagres som `ArtworkImage` med lagringsnøkkel, ikke som offentlig URL.

## Senere steg

Import fra Google Sheet og Google Disk kommer senere. Offentlig galleri er heller ikke med ennå. Slettede verk vises ikke i listen, men raden blir liggende.
