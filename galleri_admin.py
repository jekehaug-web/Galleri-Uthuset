"""Galleri admin: legge til verk og redigere metadata på importerte bilder."""

from __future__ import annotations

import datetime as dt
from typing import Any, Callable

import pandas as pd
import streamlit as st

import galleri_access as access
import galleri_schema as schema
import image_store


def render_camera_access_help() -> None:
    """Tydelig veiledning for kamera/galleri på Android og iPhone."""
    with st.expander("Slik gir du tilgang til kamera og bildegalleri (telefon)", expanded=False):
        st.markdown(
            """
På telefon bruker denne fanen nettleserens innebygde kamera- og filvelger.
Du må **tillate tilgang** når nettleseren spør — ellers får du ikke tatt bilde eller valgt fra galleriet.

### iPhone (Safari)
1. Åpne siden i **Safari** (anbefalt for kamera).
2. Trykk **Kamera**-knappen under «Ta bilde» → når iOS spør, velg **Tillat**.
3. For bildegalleri: trykk **Velg filer** → **Fotobibliotek** → tillat tilgang første gang.
4. Hvis du tidligere sa nei: **Innstillinger → Safari → Kamera** (eller **Nettsteder** → denne siden) → sett til **Tillat**.
5. Alternativt: **Innstillinger → Personvern og sikkerhet → Kamera / Bilder** → sjekk at Safari har tilgang.

### iPhone (Chrome)
1. Chrome på iOS bruker systemets tillatelser (samme som Safari under panseret).
2. Tillat kamera/bilder når dialogen kommer.
3. Om det ikke fungerer: **Innstillinger → Chrome → Kamera / Bilder → Tillat**, eller prøv Safari.

### Android (Chrome)
1. Trykk kamera- eller filknappen → velg **Tillat** / **Mens du bruker appen**.
2. For galleri: velg **Filer** / **Bilder** og gi lagringstilgang om Android spør.
3. Hvis du sa nei: trykk hengelås/info-ikonet i adresselinjen → **Tillatelser** → slå på **Kamera** (og Bilder/Filer).
4. Eller: **Innstillinger → Apper → Chrome → Tillatelser → Kamera / Bilder**.

### Tips
- Bruk **HTTPS** (Streamlit Cloud) — kamera krever sikker tilkobling.
- Lukk andre apper som bruker kameraet.
- Etter at tillatelse er gitt: oppdater siden og prøv igjen.
            """
        )


def _type_widgets(
    key_prefix: str,
    *,
    default_type: str = "",
) -> str:
    preset_idx, other_text = schema.type_choice_index(default_type)
    options = schema.TYPE_PRESETS + [schema.TYPE_OTHER_LABEL]
    choice = st.selectbox(
        "Type / teknikk",
        options=options,
        index=preset_idx,
        key=f"{key_prefix}_type_preset",
        help="Akryl, olje, akvarell — eller velg Annet og skriv fritt.",
    )
    if choice == schema.TYPE_OTHER_LABEL:
        return st.text_input(
            "Annen type / teknikk",
            value=other_text,
            key=f"{key_prefix}_type_other",
            placeholder="F.eks. pastell, kull, mixed media…",
        ).strip()
    return choice


def _status_widgets(
    key_prefix: str,
    *,
    default_status: str = schema.STATUS_I_GALLERIET_TIL_SALGS,
    default_buyer: str = "",
) -> tuple[str, str]:
    status = st.selectbox(
        "Status",
        options=schema.STATUS_OPTIONS,
        index=schema.status_index(default_status),
        key=f"{key_prefix}_status",
    )
    buyer = ""
    if status == schema.STATUS_SOLGT:
        buyer = st.text_input(
            "Kjøper",
            value=default_buyer if default_buyer else "",
            key=f"{key_prefix}_kjoper",
        ).strip()
    elif status == schema.STATUS_GITT_BORT:
        buyer = st.text_input(
            "Mottaker (valgfritt)",
            value=default_buyer if default_buyer else "",
            key=f"{key_prefix}_mottaker",
            help="Hvem fikk bildet i gave.",
        ).strip()
    return status, buyer


def _parse_date(value: object, fallback: dt.date | None = None) -> dt.date:
    if fallback is None:
        fallback = dt.date.today()
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return fallback
    if isinstance(value, dt.date) and not isinstance(value, dt.datetime):
        return value
    text = str(value).strip()
    if not text:
        return fallback
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(text[:10], fmt).date()
        except ValueError:
            continue
    try:
        return pd.to_datetime(text).date()
    except Exception:
        return fallback


def _metadata_form_fields(
    key_prefix: str,
    *,
    defaults: dict[str, Any] | None = None,
    lock_kunstner: str | None = None,
    kunstner_label: str = "Kunstner",
) -> dict[str, Any]:
    d = defaults or {}
    tittel = st.text_input(
        "Navn / tittel",
        value=str(d.get("Tittel") or ""),
        key=f"{key_prefix}_tittel",
    ).strip()
    if lock_kunstner is not None:
        st.text_input(
            "Kunstner",
            value=lock_kunstner,
            key=f"{key_prefix}_kunstner",
            disabled=True,
        )
        kunstner = lock_kunstner
    else:
        kunstner = st.text_input(
            kunstner_label,
            value=str(d.get("Kunstner") or ""),
            key=f"{key_prefix}_kunstner",
            placeholder="Navn som vises på verket",
        ).strip()
    col_a, col_b = st.columns(2)
    with col_a:
        ferdig = st.date_input(
            "Ferdig dato",
            value=_parse_date(d.get("Ferdig_Dato")),
            key=f"{key_prefix}_ferdig",
            help="Når verket ble ferdig.",
        )
        storrelse = st.text_input(
            "Størrelse",
            value=str(d.get("Størrelse") or ""),
            key=f"{key_prefix}_storrelse",
            placeholder="F.eks. 40×50 cm",
        ).strip()
    with col_b:
        verk_type = _type_widgets(key_prefix, default_type=str(d.get("Type") or ""))
        pris_raw = d.get("Pris")
        try:
            pris_default = int(float(pris_raw)) if pris_raw not in (None, "") and not (
                isinstance(pris_raw, float) and pd.isna(pris_raw)
            ) else 0
        except (TypeError, ValueError):
            pris_default = 0
        pris = st.number_input(
            "Pris (NOK)",
            min_value=0,
            step=100,
            value=pris_default,
            key=f"{key_prefix}_pris",
        )
    status, kjoper = _status_widgets(
        key_prefix,
        default_status=str(d.get("Status") or schema.STATUS_I_GALLERIET_TIL_SALGS),
        default_buyer=str(d.get("Kjøper") or ""),
    )
    notater = st.text_area(
        "Info / beskrivelse",
        value=str(d.get("Notater") or ""),
        key=f"{key_prefix}_notater",
        height=100,
    ).strip()
    st.markdown("#### Synlighet")
    vis_start = st.checkbox(
        "Vis på felles startside",
        value=schema.is_truthy(d.get("Vis_Paa_Startside"), default=True),
        key=f"{key_prefix}_vis_start",
        help="Maks 2 bilder per kunstner vises i forsiderotasjon.",
    )
    vis_kunstner = st.checkbox(
        "Vis på kunstnerside",
        value=schema.is_truthy(d.get("Vis_Paa_Kunstnerside"), default=True),
        key=f"{key_prefix}_vis_kunstner",
    )
    vis_butikk = st.checkbox(
        "Vis i nettbutikk (Galleri)",
        value=schema.is_truthy(d.get("Vis_I_Nettbutikk"), default=True),
        key=f"{key_prefix}_vis_butikk",
    )
    return {
        "Tittel": tittel,
        "Kunstner": kunstner,
        "Ferdig_Dato": ferdig.strftime("%Y-%m-%d") if ferdig else "",
        "Type": verk_type,
        "Størrelse": storrelse,
        "Pris": pris,
        "Status": status,
        "Kjøper": kjoper,
        "Notater": notater,
        "Vis_Paa_Startside": "ja" if vis_start else "nei",
        "Vis_Paa_Kunstnerside": "ja" if vis_kunstner else "nei",
        "Vis_I_Nettbutikk": "ja" if vis_butikk else "nei",
    }


def _artist_controls(
    key_prefix: str,
    *,
    actor: access.User | None,
    directory: access.Directory | None,
    current_artist_id: str = "",
) -> tuple[str | None, str | None]:
    """Returner (valgt artist_id, låst visningsnavn).

    Låst navn settes for kunstner, som ikke kan bytte artist_id.
    Administrator velger artist_id og skriver visningsnavn selv.
    """
    if actor is None or directory is None:
        return None, None
    if actor.role == access.ROLE_KUNSTNER:
        name = access.artist_display_name(directory, actor.artist_id, fallback=actor.navn)
        return actor.artist_id, name
    ids = access.artist_choice_ids(directory, current=current_artist_id)
    current = str(current_artist_id or "").strip()
    index = ids.index(current) if current in ids else 0
    if directory.default_artist_id in ids and not current:
        index = ids.index(directory.default_artist_id)
    chosen = st.selectbox(
        "Kunstner",
        options=ids,
        index=index,
        format_func=lambda aid: access.artist_label(directory, aid),
        key=f"{key_prefix}_artist_id",
    )
    return str(chosen), None


def render_add_section(
    *,
    conn,
    df: pd.DataFrame,
    store: image_store.ImageStore | None,
    clear_cache: Callable[[], None],
    actor: access.User | None = None,
    directory: access.Directory | None = None,
) -> None:
    st.markdown("### Legg til verk")
    if store is None or not store.ready:
        st.error(
            "Bildelager er ikke klart. Import krever app-lager via service account "
            "(`[connections.gsheets]` i Streamlit Secrets). "
            "Egen Disk er valgfri backup under **Backup / Disk**."
        )
        if store is not None and store.status.message:
            st.caption(store.status.message)
        return

    if store.status.backend == "service_account_drive":
        st.caption(
            "Bilder lagres i appens sky-mappe. "
            "Egen Disk er valgfri backup (Backup / Disk)."
        )
    else:
        st.warning(store.status.message)

    render_camera_access_help()

    import_mode = st.radio(
        "Hvordan vil du legge inn bilde?",
        options=["fil", "kamera"],
        format_func=lambda x: {
            "fil": "Velg fil(er) fra telefon eller PC",
            "kamera": "Ta bilde med kamera",
        }[x],
        horizontal=True,
        key="admin_import_mode",
    )

    uploaded_files: list[Any] = []
    camera_file = None

    if import_mode == "fil":
        uploaded = st.file_uploader(
            "Velg ett eller flere bilder",
            type=["png", "jpg", "jpeg", "webp"],
            accept_multiple_files=True,
            key="admin_file_uploader",
            help="Fra galleri/filer på telefonen, eller fra PC.",
        )
        uploaded_files = list(uploaded or [])
    else:
        camera_file = st.camera_input(
            "Ta bilde",
            key="admin_camera",
            help="Fungerer i mobilnettleser når kamera-tillatelse er gitt.",
        )

    # Felles metadata — brukes for enkeltbilde, eller som mal ved flere filer
    multi = import_mode == "fil" and len(uploaded_files) > 1
    if multi:
        st.info(
            f"{len(uploaded_files)} filer valgt. Fyll inn felles metadata under; "
            "hvert bilde får egen rad (tittel får filnavn hvis du lar tittel stå tom)."
        )

    chosen_artist_id, locked_name = _artist_controls(
        "admin_new",
        actor=actor,
        directory=directory,
    )
    fields = _metadata_form_fields(
        "admin_new",
        lock_kunstner=locked_name,
        kunstner_label="Visningsnavn",
    )

    can_save = bool(uploaded_files) or camera_file is not None
    if st.button("Lagre verk", type="primary", disabled=not can_save, key="admin_save_new"):
        if not can_save:
            st.warning("Velg minst ett bilde eller ta et bilde med kamera.")
            return
        if not multi and not fields["Tittel"]:
            st.warning("Fyll inn navn / tittel.")
            return

        payloads: list[tuple[bytes, str, str]] = []
        if camera_file is not None:
            name = f"kamera_{dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
            payloads.append((camera_file.getvalue(), name, "image/jpeg"))
        for uf in uploaded_files:
            payloads.append((uf.getvalue(), uf.name, _guess_mimetype(uf.name)))

        try:
            with st.spinner("Lagrer bilde(r) og oppdaterer Sheets…"):
                rows = []
                today = dt.date.today().strftime("%Y-%m-%d")
                assert store is not None
                for data, filename, mime in payloads:
                    base_title = fields["Tittel"]
                    if not base_title:
                        base_title = _file_stem(filename)
                    safe_title = "".join(
                        c if c.isalnum() or c in "-_ " else "_" for c in base_title
                    )[:60]
                    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                    ext = ".jpg"
                    lower = filename.lower()
                    if lower.endswith(".png"):
                        ext = ".png"
                    elif lower.endswith(".webp"):
                        ext = ".webp"
                    elif lower.endswith((".jpg", ".jpeg")):
                        ext = ".jpg"
                    store_name = f"{safe_title}_{stamp}{ext}"
                    bilde_id = store.store(data, store_name, mimetype=mime)
                    row = schema.empty_row()
                    row.update(fields)
                    if actor is not None and directory is not None:
                        row.update(
                            access.assign_artist(
                                row,
                                actor=actor,
                                directory=directory,
                                chosen_artist_id=chosen_artist_id,
                            )
                        )
                    row["Tittel"] = base_title
                    row["Dato_Opprettet"] = today
                    row["Bilde_ID"] = bilde_id
                    rows.append(row)

                updated = pd.concat([df, pd.DataFrame(rows)], ignore_index=True)
                updated = schema.ensure_schema(updated)
                conn.update(data=updated[schema.SCHEMA_COLUMNS])
                clear_cache()
                where = (
                    "app-lager + Sheets"
                    if store.status.backend == "service_account_drive"
                    else "lokalt lager + Sheets"
                )
                if len(rows) == 1:
                    st.success(f"«{rows[0]['Tittel']}» er lagret ({where}).")
                else:
                    st.success(f"{len(rows)} verk er lagret ({where}).")
                st.rerun()
        except Exception as err:
            st.error(f"Kunne ikke lagre: {err}")


def _file_stem(filename: str) -> str:
    name = filename.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    if "." in name:
        return name.rsplit(".", 1)[0]
    return name or "Uten tittel"


def render_edit_section(
    *,
    conn,
    df: pd.DataFrame,
    clear_cache: Callable[[], None],
    actor: access.User | None = None,
    directory: access.Directory | None = None,
) -> None:
    st.markdown("### Rediger metadata")
    work_full = schema.ensure_schema(df)
    if actor is not None and directory is not None:
        visible = access.filter_dataframe(
            work_full,
            actor,
            default_artist_id=directory.default_artist_id,
        )
    else:
        visible = work_full
    if visible.empty:
        st.info("Ingen verk å redigere ennå. Legg til et bilde over.")
        return

    labels = []
    for pos, (_, row) in enumerate(visible.iterrows()):
        tittel = row.get("Tittel") or "Uten tittel"
        status = row.get("Status") or ""
        labels.append(f"{tittel} — {status} (#{pos})")

    pick = st.selectbox(
        "Velg verk",
        options=list(range(len(visible))),
        format_func=lambda i: labels[i],
        key="admin_edit_pick",
    )
    row = visible.iloc[pick]
    src_index = visible.index[pick]
    bilde_id = row.get("Bilde_ID")
    kind, value = image_store.resolve_display_image(bilde_id)
    title = str(row.get("Tittel") or "")
    if kind == "url":
        st.image(value, caption=title, use_container_width=True)
    elif kind == "path":
        st.image(str(value), caption=title, use_container_width=True)
    else:
        st.caption("Dette verket har ingen Bilde_ID — metadata kan likevel oppdateres.")

    # Unik key-prefix per verk, så feltene lastes på nytt ved bytte.
    row_key = str(row.get("Bilde_ID") or src_index)
    defaults = {col: row.get(col) for col in schema.SCHEMA_COLUMNS}
    chosen_artist_id, locked_name = _artist_controls(
        f"admin_edit_{row_key}",
        actor=actor,
        directory=directory,
        current_artist_id=str(row.get("artist_id") or ""),
    )
    fields = _metadata_form_fields(
        f"admin_edit_{row_key}",
        defaults=defaults,
        lock_kunstner=locked_name,
        kunstner_label="Visningsnavn",
    )

    col_save, col_hint = st.columns([1, 2])
    with col_save:
        save = st.button("Lagre endringer", type="primary", key="admin_save_edit")
    with col_hint:
        st.caption("Bildfilen endres ikke — kun metadata i Sheets.")

    if save:
        if not fields["Tittel"]:
            st.warning("Navn / tittel kan ikke være tom.")
            return
        try:
            if actor is not None and directory is not None:
                if not access.can_edit_artwork(
                    actor,
                    row.get("artist_id"),
                    default_artist_id=directory.default_artist_id,
                ):
                    st.error("Du kan ikke endre dette verket.")
                    return
                fields = access.assign_artist(
                    fields,
                    actor=actor,
                    directory=directory,
                    chosen_artist_id=chosen_artist_id,
                    existing_artist_id=str(row.get("artist_id") or ""),
                )
            updated = work_full.copy()
            for key, value in fields.items():
                updated.at[src_index, key] = value
            # Behold Dato_Opprettet og Bilde_ID
            updated = schema.ensure_schema(updated)
            conn.update(data=updated[schema.SCHEMA_COLUMNS])
            clear_cache()
            st.success(f"Metadata for «{fields['Tittel']}» er oppdatert.")
            st.rerun()
        except Exception as err:
            st.error(f"Kunne ikke oppdatere: {err}")


def render_galleri_admin_tab(
    *,
    conn,
    df: pd.DataFrame,
    store: image_store.ImageStore | None,
    clear_cache: Callable[[], None],
    actor: access.User | None = None,
    directory: access.Directory | None = None,
) -> None:
    st.subheader("Galleri admin")
    st.write(
        "Her legger du inn nye verk (filvalg eller kamera) og redigerer metadata "
        "på bilder som allerede er importert."
    )
    if actor is not None and actor.role == access.ROLE_KUNSTNER and directory is not None:
        name = access.artist_display_name(directory, actor.artist_id, fallback=actor.navn)
        st.caption(f"Du registrerer verk for {name}.")

    work = schema.ensure_schema(df)
    sub_add, sub_edit = st.tabs(["➕ Legg til", "✏️ Rediger"])

    with sub_add:
        render_add_section(
            conn=conn,
            df=work,
            store=store,
            clear_cache=clear_cache,
            actor=actor,
            directory=directory,
        )

    with sub_edit:
        render_edit_section(
            conn=conn,
            df=work,
            clear_cache=clear_cache,
            actor=actor,
            directory=directory,
        )
