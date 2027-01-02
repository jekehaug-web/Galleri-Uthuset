"""Norsk veiviser for å koble Hannes egen Google Disk til Galleri Uthuset."""

from __future__ import annotations

import streamlit as st

import drive_auth as da
import image_store

DRIVE_CALLBACK_RESULT_KEY = "drive_oauth_callback_result"


def _default_redirect_uri() -> str:
    """Beste gjetning for Disk-OAuth redirect. Aldri /oauth2callback."""
    try:
        return da.resolve_drive_redirect_uri(
            st.secrets,
            session_value=st.session_state.get("oauth_redirect_uri"),
            local_value=da.load_local_config().get("oauth_redirect_uri"),
        )
    except ValueError:
        return da.DEFAULT_DRIVE_REDIRECT_URI


def _append_oauth_to_secrets_toml(
    client_id: str,
    client_secret: str,
    redirect_uri: str = "http://localhost:8501/",
) -> str | None:
    """Prøv å legge OAuth-klient inn i lokal secrets.toml. Returnerer sti eller None."""
    path = da.STREAMLIT_DIR / "secrets.toml"
    redir = redirect_uri.rstrip("/") + "/"
    block = (
        "\n# --- OAuth for Hannes egen Drive (veiviser) ---\n"
        "[galleri.oauth]\n"
        f'client_id = "{client_id}"\n'
        f'client_secret = "{client_secret}"\n'
        f'redirect_uri = "{redir}"\n'
    )
    da.STREAMLIT_DIR.mkdir(parents=True, exist_ok=True)
    if path.exists():
        text = path.read_text(encoding="utf-8")
        if "[galleri.oauth]" in text:
            # Enkel erstatning av blokken
            import re

            text = re.sub(
                r"\n?# --- OAuth.*?(?=\n\[(?!galleri\.oauth)|\Z)",
                "\n",
                text,
                flags=re.S,
            )
            if "[galleri.oauth]" in text:
                text = re.sub(
                    r"\[galleri\.oauth\][^\[]*",
                    block.lstrip() + "\n",
                    text,
                    count=1,
                )
            else:
                text = text.rstrip() + "\n" + block
        else:
            text = text.rstrip() + "\n" + block
        path.write_text(text, encoding="utf-8")
    else:
        path.write_text(
            "# Opprettet av Drive-veiviseren\n" + block,
            encoding="utf-8",
        )
    return str(path)


def handle_oauth_callback_early() -> None:
    """
    Bytt Disk-OAuth `code` mot token uansett hvilken side Google lander på.
    Må kjøre før meny og før Kunstnerportal-faner.
    """
    query = st.query_params
    pending = da.load_pending_oauth()
    if not da.is_drive_oauth_callback(query, pending=pending):
        return

    code = da.query_value(query, "code")
    if code and st.session_state.get("_oauth_code_handled") == code:
        try:
            st.query_params.clear()
        except Exception:
            pass
        return

    result = da.complete_drive_oauth_callback(
        secrets=st.secrets,
        query=query,
        pending=pending,
        session_redirect=st.session_state.get("oauth_redirect_uri"),
        local_redirect=da.load_local_config().get("oauth_redirect_uri"),
    )
    if not result.get("handled"):
        return

    if code:
        st.session_state["_oauth_code_handled"] = code
    st.session_state[DRIVE_CALLBACK_RESULT_KEY] = result
    st.session_state["show_wizard"] = True
    st.session_state["wizard_step"] = 5 if result.get("ok") else 4
    st.session_state["drive_open_disk_tab"] = True
    st.session_state["pending_top_menu"] = "Kunstnerportal"
    try:
        st.query_params.clear()
    except Exception:
        pass
    st.rerun()


def render_drive_callback_banner() -> None:
    result = st.session_state.get(DRIVE_CALLBACK_RESULT_KEY)
    if not result:
        return
    if result.get("ok"):
        email = result.get("email")
        who = f" ({email})" if email else ""
        st.success(
            f"Google Disk er koblet{who}. "
            "Åpne fanen **Disk** i Kunstnerportalen for å velge mappe om det trengs."
        )
    elif result.get("error"):
        st.error(result["error"])


def _handle_oauth_callback() -> bool:
    """Beholdt for veiviseren: callback er allerede håndtert tidlig i appen."""
    result = st.session_state.get(DRIVE_CALLBACK_RESULT_KEY)
    if not result:
        return False
    if result.get("ok"):
        email = result.get("email")
        st.success(
            f"Google-konto koblet{f' ({email})' if email else ''}. "
            "Velg mappe i neste steg."
        )
        return True
    if result.get("error"):
        st.error(result["error"])
        return True
    return False


def render_connection_banner() -> dict:
    status = da.connection_status(st.secrets)
    cols = st.columns([2, 2, 2, 1])
    with cols[0]:
        if status["using_own_drive"]:
            st.success("Google Disk: tilkoblet")
        elif status["mode"] == "oauth":
            st.warning("Innlogget — mangler Disk-mappe")
        else:
            st.warning("Google Disk er ikke koblet")
        st.caption("Nye bilder lagres på Disk når koblingen er klar. Ellers brukes lokalt lager.")
    with cols[1]:
        email = status.get("connected_email") or "—"
        folder = status.get("folder_name") or status.get("folder_id") or "—"
        st.caption(f"Konto: {email}")
        st.caption(f"Bildemappe: {folder}")
    with cols[2]:
        last = status.get("last_backup") or "Ingen ennå"
        st.caption("Sist lagret på Disk")
        st.write(last)
    with cols[3]:
        if st.button("Veiviser", use_container_width=True):
            st.session_state["wizard_step"] = st.session_state.get("wizard_step") or 1
            st.session_state["show_wizard"] = True
    return status


def render_wizard() -> None:
    _handle_oauth_callback()

    step = int(st.session_state.get("wizard_step", 1))
    st.subheader("Veiviser: Lagre bilder på din Google Disk")
    st.caption(
        "Til produksjonsversjonen er klar, lagres opplastede bilder på *din* Google Disk. "
        "Johnny kan hjelpe med steg 2 én gang. Uten kobling lagres bilder lokalt som reserve."
    )

    steps = [
        "1. Oversikt",
        "2. Google Cloud",
        "3. Nøkler i appen",
        "4. Logg inn",
        "5. Velg mappe",
        "6. Ferdig",
    ]
    st.write(" → ".join(f"**{s}**" if i + 1 == step else s for i, s in enumerate(steps)))
    st.divider()

    if step <= 1:
        _step_overview()
    elif step == 2:
        _step_google_cloud()
    elif step == 3:
        _step_secrets()
    elif step == 4:
        _step_login()
    elif step == 5:
        _step_folder()
    else:
        _step_done()


def _nav(prev: int | None, nxt: int | None) -> None:
    c1, c2, c3 = st.columns([1, 1, 2])
    with c1:
        if prev is not None and st.button("← Tilbake", key=f"wiz_back_{prev}_{nxt}"):
            st.session_state["wizard_step"] = prev
            st.rerun()
    with c2:
        if nxt is not None and st.button("Neste →", key=f"wiz_next_{prev}_{nxt}", type="primary"):
            st.session_state["wizard_step"] = nxt
            st.rerun()


def _step_overview() -> None:
    st.markdown(
        """
### Hva skjer?

1. Du (eller Johnny) lager én gang en «nøkkel» i Google Cloud, så appen får lov til å snakke med Drive.
2. Du logger inn med **din** Google-konto i denne veiviseren.
3. Du velger eller lager en mappe (f.eks. *Bildearkiv – Galleri Uthuset*).
4. Når du registrerer verk, lastes bildene opp dit — dette er bildelageret til produksjonsversjonen er klar. Metadata (tittel, status, …) ligger fortsatt i Google Sheets som før.
5. Hvis Disk ikke er koblet, viser appen en tydelig melding og lagrer lokalt som reserve.

**Sikkerhet:** Hemmeligheter lagres lokalt i `.streamlit/` (gitignorert) eller i Streamlit Cloud Secrets — aldri i GitHub.
        """
    )
    status = da.connection_status(st.secrets)
    if status["using_own_drive"]:
        st.success("Du er allerede koblet til egen Disk. Du kan gå direkte til steg 6 eller koble på nytt.")
    _nav(None, 2)


def _step_google_cloud() -> None:
    st.markdown(
        """
### Engangoppsett i Google Cloud (Johnny / Hanne)

Gjør dette én gang. Bruk gjerne Google-kontoen som eier galleriet.

1. Gå til [Google Cloud Console](https://console.cloud.google.com/) og velg eller lag et prosjekt (f.eks. `galleriuthuset`).
2. **Aktiver API:** *APIer og tjenester → Bibliotek* → søk etter **Google Drive API** → Aktiver.
3. **OAuth-samtykkeskjerm:** *APIer og tjenester → OAuth-samtykkeskjerm*
   - Brukertype: **Ekstern** (eller Intern hvis det er Google Workspace)
   - App-navn: `Galleri Uthuset`
   - Support-e-post: din e-post
   - Legg til **testbrukere**: Hannes Gmail (påkrevd mens appen er i testmodus)
4. **Opprett OAuth-klient:** *APIer og tjenester → Legitimasjon → Opprett legitimasjon → OAuth-klient-ID*
   - App-type: **Nettapplikasjon**
   - Navn: `Galleri Uthuset Streamlit`
   - Autoriserte omdirigerings-URI-er for **Disk**:
     - Lokalt: `http://localhost:8501/`
     - Streamlit Cloud (etter deploy): `https://DIN-APP.streamlit.app/`
   - Hvis samme klient også brukes til **Google-pålogging**, legg i tillegg inn:
     - `http://localhost:8501/oauth2callback`
     - `https://DIN-APP.streamlit.app/oauth2callback`
   - Ikke bruk `/oauth2callback` som Disk-adresse.
5. Kopier **Klient-ID** og **Klienthemmelighet** til neste steg.

Når Disk er koblet, trenger bildelagringen ikke service account.
Sheets kan fortsatt bruke den eksisterende service account.
        """
    )
    _nav(1, 3)


def _step_secrets() -> None:
    st.markdown("### Legg inn OAuth-nøkler")
    existing = da.oauth_client_from_secrets(st.secrets)
    missing = da.missing_drive_oauth_message(st.secrets)
    if existing:
        source_hint = "Fant `client_id` i Streamlit secrets."
        if not (
            da._safe_secrets_get(st.secrets, "galleri", "oauth", "client_id")
            or da._safe_secrets_get(st.secrets, "oauth", "client_id")
        ):
            source_hint = (
                "Fant klient fra `[auth]` (samme Web-klient som Google-pålogging). "
                "Disk bruker fortsatt egen omdirigering til app-roten."
            )
        st.info(source_hint)
        st.code(f"client_id = {existing['client_id'][:12]}…", language="text")
    elif missing:
        st.warning(missing)

    with st.form("oauth_secrets_form"):
        client_id = st.text_input("Klient-ID", value=existing["client_id"] if existing else "")
        client_secret = st.text_input(
            "Klienthemmelighet",
            type="password",
            value=existing["client_secret"] if existing else "",
        )
        redirect_uri = st.text_input(
            "Omdirigerings-URI for Disk (app-roten, ikke /oauth2callback)",
            value=_default_redirect_uri(),
        )
        submitted = st.form_submit_button("Lagre lokalt i secrets.toml")

    if submitted:
        if not client_id or not client_secret:
            st.warning("Fyll inn både klient-ID og hemmelighet.")
        else:
            try:
                normalized = da.normalize_drive_redirect_uri(redirect_uri.strip())
            except ValueError as err:
                st.error(str(err))
                normalized = None
            if normalized:
                path = _append_oauth_to_secrets_toml(
                    client_id.strip(),
                    client_secret.strip(),
                    normalized,
                )
                da.save_local_config({"oauth_redirect_uri": normalized})
                st.session_state["oauth_redirect_uri"] = normalized
                st.success(
                    f"Lagret OAuth-klient i `{path}`. "
                    "Start Streamlit på nytt (stop/start) så secrets lastes inn, "
                    "deretter gå til neste steg."
                )
                st.markdown("**For Streamlit Cloud:** lim også inn dette under *Settings → Secrets*:")
                st.code(
                    da.secrets_toml_snippet_for_oauth(client_id.strip(), client_secret.strip()),
                    language="toml",
                )

    st.markdown(
        """
Alternativt kan du redigere `.streamlit/secrets.toml` manuelt, eller kjøre:

```bash
python scripts/drive_oauth_connect.py
```

etter at `client_id` / `client_secret` ligger i secrets.
        """
    )
    _nav(2, 4)


def _exchange_pasted_code(client: dict, redirect_uri: str, pasted: str) -> None:
    code = pasted.strip()
    state = None
    if "code=" in code or "://" in code:
        from urllib.parse import parse_qs, urlparse as _urlparse

        parsed = _urlparse(code)
        qs = parse_qs(parsed.query)
        code = (qs.get("code") or [code])[0]
        state = (qs.get("state") or [None])[0]
    pending = da.load_pending_oauth() or {}
    query = {"code": code, "state": state or pending.get("state")}
    result = da.complete_drive_oauth_callback(
        secrets=st.secrets,
        query=query,
        pending=pending,
        session_redirect=redirect_uri,
        local_redirect=da.load_local_config().get("oauth_redirect_uri"),
    )
    if result.get("ok"):
        email = result.get("email")
        st.session_state[DRIVE_CALLBACK_RESULT_KEY] = result
        st.success(f"Innlogging OK{f' ({email})' if email else ''}.")
        st.session_state["wizard_step"] = 5
        st.session_state["drive_open_disk_tab"] = True
        st.rerun()
    st.error(result.get("error") or "Innlogging feilet.")


def _step_login() -> None:
    st.markdown("### Logg inn med Hannes Google-konto")
    client = da.oauth_client_from_secrets(st.secrets)
    if not client:
        st.warning(
            da.missing_drive_oauth_message(st.secrets)
            or "Mangler OAuth-nøkler. Gå tilbake til steg 3 og lagre klient-ID/hemmelighet."
        )
        _nav(3, None)
        return

    try:
        redirect_uri = da.resolve_drive_redirect_uri(
            st.secrets,
            session_value=st.session_state.get("oauth_redirect_uri"),
            local_value=da.load_local_config().get("oauth_redirect_uri"),
        )
    except ValueError as err:
        st.error(str(err))
        _nav(3, None)
        return
    st.session_state["oauth_redirect_uri"] = redirect_uri
    st.caption(f"Omdirigering for Disk: `{redirect_uri}`")
    st.caption("Dette er app-roten. Google-pålogging i Kunstnerportalen bruker `/oauth2callback`.")

    token = da.load_token_dict(st.secrets)
    if token and token.get("refresh_token"):
        try:
            service, _ = da.get_drive_service(st.secrets, prefer="oauth")
            email = da.get_user_email(service)
            st.success(f"Allerede innlogget{f' som {email}' if email else ''}.")
            if email:
                da.save_local_config({"connected_email": email, "drive_mode": "oauth"})
            _nav(3, 5)
            return
        except Exception as err:
            st.warning(f"Lagret token virker ikke ({err}). Logg inn på nytt.")

    try:
        started = da.begin_drive_oauth(client, redirect_uri)
        url = started["auth_url"]
        st.session_state["oauth_state"] = started["state"]
    except Exception as err:
        st.error(da.norwegian_oauth_error(err))
        _nav(3, None)
        return

    st.link_button("Åpne Google-innlogging", url, type="primary")
    st.markdown(
        "Etter innlogging sender Google deg tilbake til appen. "
        "Koden byttes automatisk, også om du lander på startsiden. "
        "Hvis det ikke skjer: kopier hele adresselinjen (eller `code=`-verdien) og lim inn under."
    )

    with st.form("oauth_code_form"):
        pasted = st.text_input("Lim inn autorisasjonskode eller hele redirect-URL")
        ok = st.form_submit_button("Fullfør innlogging")
    if ok and pasted:
        _exchange_pasted_code(client, redirect_uri, pasted)

    st.markdown(
        """
**Tips for Streamlit Cloud:** Etter lokal innlogging, kopier `refresh_token` fra
`.streamlit/drive_token.json` inn i Cloud Secrets under `[galleri.oauth]`,
så trenger du ikke logge inn i nettleseren på nytt der.
        """
    )
    _nav(3, None)


def _step_folder() -> None:
    st.markdown("### Velg eller lag arkivmappe")
    try:
        service, mode = da.get_drive_service(st.secrets, prefer="oauth")
    except Exception as err:
        st.error(f"Ikke innlogget med OAuth: {err}")
        _nav(4, None)
        return

    email = da.get_user_email(service)
    if email:
        st.caption(f"Innlogget som {email}")

    existing = da.resolve_folder_id(st.secrets)
    if existing:
        meta = da.get_folder_meta(service, existing)
        if meta:
            st.info(f"Nåværende mappe: **{meta['name']}** (`{meta['id']}`)")

    known = da.get_folder_meta(service, image_store.KNOWN_BILDER_FOLDER_ID)
    if known:
        st.markdown("#### Eksisterende bildemappe")
        st.caption(
            f"Mappen **{known['name']}** finnes allerede på Disk. "
            "Bruk den hvis dette er galleriets bildearkiv."
        )
        if st.button(f"Bruk «{known['name']}»", type="primary", key="use_known_bilder_folder"):
            da.save_local_config(
                {
                    "drive_folder_id": known["id"],
                    "drive_folder_name": known["name"],
                    "drive_mode": "oauth",
                    "connected_email": email or "",
                }
            )
            st.success(f"Valgte «{known['name']}».")
            st.session_state["wizard_step"] = 6
            st.rerun()
    else:
        st.caption(
            "Fant ikke den kjente bildemappen på denne kontoen. "
            "Velg en eksisterende mappe under, eller lim inn mappe-ID."
        )

    st.markdown("#### Lag ny mappe")
    with st.form("create_folder_form"):
        name = st.text_input("Mappenavn", value=da.DEFAULT_ARCHIVE_NAME)
        create = st.form_submit_button("Opprett mappe på min Disk")
    if create:
        try:
            folder = da.create_archive_folder(service, name.strip() or da.DEFAULT_ARCHIVE_NAME)
            da.save_local_config(
                {
                    "drive_folder_id": folder["id"],
                    "drive_folder_name": folder["name"],
                    "drive_mode": "oauth",
                    "connected_email": email or "",
                }
            )
            st.success(f"Opprettet «{folder['name']}».")
            st.session_state["wizard_step"] = 6
            st.rerun()
        except Exception as err:
            st.error(f"Kunne ikke opprette mappe: {err}")

    st.markdown("#### Eller velg eksisterende mappe i Min disk (rot)")
    try:
        folders = da.list_drive_folders(service)
    except Exception as err:
        folders = []
        st.warning(f"Kunne ikke liste mapper: {err}")

    if folders:
        labels = {f"{f['name']} ({f['id'][:8]}…)": f for f in folders}
        choice = st.selectbox("Mapper", options=list(labels.keys()))
        if st.button("Bruk valgt mappe"):
            folder = labels[choice]
            da.save_local_config(
                {
                    "drive_folder_id": folder["id"],
                    "drive_folder_name": folder["name"],
                    "drive_mode": "oauth",
                    "connected_email": email or "",
                }
            )
            st.success(f"Valgte «{folder['name']}».")
            st.session_state["wizard_step"] = 6
            st.rerun()
    else:
        st.caption("Ingen mapper funnet i roten — lag en ny over, eller lim inn mappe-ID under.")

    st.markdown("#### Eller lim inn mappe-ID / Drive-lenke")
    with st.form("paste_folder_form"):
        raw = st.text_input("Mappe-ID eller lenke")
        use = st.form_submit_button("Bruk denne mappen")
    if use and raw.strip():
        folder_id = raw.strip()
        if "/folders/" in folder_id:
            folder_id = folder_id.split("/folders/")[-1].split("?")[0].split("/")[0]
        meta = da.get_folder_meta(service, folder_id)
        if not meta:
            st.error("Fant ikke mappen. Sjekk ID og at kontoen har tilgang.")
        else:
            da.save_local_config(
                {
                    "drive_folder_id": meta["id"],
                    "drive_folder_name": meta["name"],
                    "drive_mode": "oauth",
                    "connected_email": email or "",
                }
            )
            st.success(f"Valgte «{meta['name']}».")
            st.session_state["wizard_step"] = 6
            st.rerun()

    _nav(4, 6 if existing else None)


def _step_done() -> None:
    status = da.connection_status(st.secrets)
    st.markdown("### Ferdig")
    if status["using_own_drive"]:
        email = status.get("connected_email")
        who = f" som {email}" if email else ""
        st.success(
            f"Tilkoblet{who}. "
            f"Arkivmappe: **{status.get('folder_name') or status.get('folder_id')}**."
        )
        st.markdown(
            """
Når du lagrer verk under **Galleri admin** eller **Registrer verk**, lastes bildene opp til denne mappen.
Dette er midlertidig bildelager til produksjonsversjonen er klar. Sheets er uendret.

**Streamlit Cloud:** lim inn OAuth-blokk + `drive_folder_id` fra lokal config inn i Cloud Secrets.
Se også `.streamlit/drive_token.json` → `refresh_token`.
            """
        )
        client = da.oauth_client_from_secrets(st.secrets)
        token = da.load_token_dict(st.secrets) or {}
        if client:
            st.code(
                da.secrets_toml_snippet_for_oauth(
                    client["client_id"],
                    client["client_secret"],
                    refresh_token=token.get("refresh_token"),
                    folder_id=status.get("folder_id"),
                    folder_name=status.get("folder_name"),
                ),
                language="toml",
            )
    else:
        st.warning("Mangler fortsatt mappe eller OAuth. Gå tilbake og fullfør steg 4–5.")

    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("← Til mappevalg"):
            st.session_state["wizard_step"] = 5
            st.rerun()
    with c2:
        if st.button("Koble fra OAuth"):
            da.clear_oauth_connection()
            st.session_state["wizard_step"] = 1
            st.warning(
                "Disk-tilkobling fjernet. Bilder lagres lokalt som reserve "
                "til Disk kobles på nytt."
            )
            st.rerun()
    with c3:
        if st.button("Lukk veiviser"):
            st.session_state["show_wizard"] = False
            st.rerun()
