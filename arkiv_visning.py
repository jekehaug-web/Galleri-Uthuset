"""Kunstnervennlig visning av bildearkivet: serier, stikkord, arbeidsstatus og historikk."""

from __future__ import annotations

import html
from typing import Callable

import pandas as pd
import streamlit as st

import galleri_schema as schema
import image_store


def _safe(text: object) -> str:
    return html.escape("" if text is None else str(text))


def render_tag_chips(tags_value: object) -> None:
    tags = schema.parse_tags(tags_value)
    if not tags:
        return
    chips = "".join(f'<span class="gu-chip">{_safe(tag)}</span>' for tag in tags)
    st.markdown(f'<div class="gu-chip-row">{chips}</div>', unsafe_allow_html=True)


def render_history_timeline(history_value: object) -> None:
    events = schema.parse_history(history_value)
    if not events:
        st.caption("Ingen hendelser notert ennå.")
        return
    items = "".join(
        f'<div class="gu-history-item">{_safe(schema.format_history_line(event))}</div>'
        for event in reversed(events)
    )
    st.markdown(f'<div class="gu-history">{items}</div>', unsafe_allow_html=True)


def render_work_meta(row: pd.Series) -> None:
    serie = schema.serie_label(row.get("Serie"))
    arbeid = schema.normalize_arbeidsstatus(row.get("Arbeidsstatus"))
    st.markdown(
        f'<div class="gu-work-meta">'
        f'<span class="gu-work-status">{_safe(arbeid)}</span>'
        f'<span class="gu-series-pill">{_safe(serie)}</span>'
        f"</div>",
        unsafe_allow_html=True,
    )
    render_tag_chips(row.get("Tagger"))


def _filter_archive(df: pd.DataFrame) -> pd.DataFrame:
    work = schema.ensure_schema(df)
    if work.empty:
        return work

    series = schema.unique_series(work)
    tags = schema.unique_tags(work)
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        serie_choice = st.selectbox(
            "Serie",
            options=["Alle serier"] + series + (
                [schema.SERIE_NONE_LABEL]
                if any(not schema.normalize_serie(v) for v in work["Serie"].tolist())
                else []
            ),
            key="arkiv_filter_serie",
        )
    with col_b:
        tag_choice = st.selectbox(
            "Stikkord",
            options=["Alle stikkord"] + tags,
            key="arkiv_filter_tag",
        )
    with col_c:
        arbeid_choice = st.selectbox(
            "Arbeidsstatus",
            options=["Alle"] + schema.ARBEIDSSTATUS_OPTIONS,
            key="arkiv_filter_arbeid",
        )

    subset = work
    if serie_choice == schema.SERIE_NONE_LABEL:
        subset = subset[subset["Serie"].map(lambda v: not schema.normalize_serie(v))]
    elif serie_choice != "Alle serier":
        subset = subset[subset["Serie"].map(schema.normalize_serie) == serie_choice]
    if tag_choice != "Alle stikkord":
        subset = subset[subset["Tagger"].map(lambda v: schema.tags_contain(v, tag_choice))]
    if arbeid_choice != "Alle":
        subset = subset[
            subset["Arbeidsstatus"].map(schema.normalize_arbeidsstatus) == arbeid_choice
        ]
    return subset


def _show_image(bilde_id: object, caption: str) -> None:
    kind, value = image_store.resolve_display_image(bilde_id)
    if kind == "url":
        st.image(value, caption=caption)
    elif kind == "path":
        st.image(str(value), caption=caption)
    else:
        st.info(f"Mangler bilde for «{caption}»")


def render_mitt_galleri(df: pd.DataFrame) -> None:
    st.subheader("Mitt galleri")
    st.caption("Verkene er samlet i serier. Filtrer på serie, egne stikkord eller hvor de er i arbeidet.")
    work = schema.ensure_schema(df)
    if work.empty:
        st.caption("Dette arkivet er tomt. Bruk Galleri admin for å legge inn det første verket.")
        return

    subset = _filter_archive(work)
    if subset.empty:
        st.info("Ingen verk matcher filtrene.")
        return

    grouped: dict[str, list[pd.Series]] = {}
    for _, row in subset.iterrows():
        key = schema.serie_label(row.get("Serie"))
        grouped.setdefault(key, []).append(row)

    # «Uten serie» sist, ellers alfabetisk.
    names = sorted(
        grouped.keys(),
        key=lambda name: (name == schema.SERIE_NONE_LABEL, name.casefold()),
    )
    for name in names:
        rows = grouped[name]
        count = len(rows)
        st.markdown(
            f'<div class="gu-series-title">{_safe(name)}'
            f'<span class="gu-series-count">{count} verk</span></div>',
            unsafe_allow_html=True,
        )
        cols = st.columns(3)
        for pos, row in enumerate(rows):
            with cols[pos % 3]:
                title = row.get("Tittel") or "Uten tittel"
                _show_image(row.get("Bilde_ID"), str(title))
                render_work_meta(row)
                with st.expander("Se detaljer"):
                    st.write(f"**Kunstner:** {row.get('Kunstner') or 'Ukjent'}")
                    st.write(
                        f"**Arbeidsstatus:** {schema.normalize_arbeidsstatus(row.get('Arbeidsstatus'))}"
                    )
                    st.write(f"**Salgsstatus:** {row.get('Status') or ''}")
                    st.write(f"**Serie:** {schema.serie_label(row.get('Serie'))}")
                    tags = schema.parse_tags(row.get("Tagger"))
                    st.write(f"**Stikkord:** {', '.join(tags) if tags else '—'}")
                    if row.get("Type"):
                        st.write(f"**Type:** {row['Type']}")
                    if row.get("Størrelse"):
                        st.write(f"**Størrelse:** {row['Størrelse']}")
                    if row.get("Ferdig_Dato"):
                        st.write(f"**Ferdig dato:** {row['Ferdig_Dato']}")
                    if row.get("Pris") not in (None, ""):
                        st.write(f"**Pris:** {row.get('Pris')},-")
                    if row["Status"] == schema.STATUS_SOLGT:
                        st.write(f"**Kjøper:** {row.get('Kjøper') or '—'}")
                    elif row["Status"] == schema.STATUS_GITT_BORT and row.get("Kjøper"):
                        st.write(f"**Mottaker:** {row['Kjøper']}")
                    st.write(f"**Notater:** {row.get('Notater') or '—'}")
                    st.markdown("**Historikk**")
                    render_history_timeline(row.get("Historikk"))


def render_history_editor(
    *,
    conn,
    work: pd.DataFrame,
    pick: int,
    clear_cache: Callable[[], None],
) -> None:
    """Noter salg, gave eller kastet — med dato, og ved salg: hvem og pris."""
    row = work.iloc[pick]
    row_key = str(row.get("Bilde_ID") or work.index[pick])
    nonce = int(st.session_state.get(f"hist_nonce_{row_key}", 0))
    st.markdown("#### Historikk for dette verket")
    st.caption("Noter det som har skjedd: solgt, gitt bort eller kastet. Datoen følger med.")
    render_history_timeline(row.get("Historikk"))

    kind_label = st.selectbox(
        "Hva har skjedd?",
        options=["Solgt", "Gave", "Kastet"],
        key=f"hist_kind_{row_key}_{nonce}",
    )
    kind = {"Solgt": schema.HIST_SOLGT, "Gave": schema.HIST_GAVE, "Kastet": schema.HIST_KASTET}[
        kind_label
    ]
    dato = st.date_input("Dato", key=f"hist_dato_{row_key}_{nonce}")
    hvem = ""
    pris: int | str = ""
    confirm = True
    if kind == schema.HIST_SOLGT:
        hvem = st.text_input("Kjøper", key=f"hist_hvem_{row_key}_{nonce}").strip()
        pris = st.number_input(
            "Pris ved salg (NOK)",
            min_value=0,
            step=100,
            key=f"hist_pris_{row_key}_{nonce}",
        )
    elif kind == schema.HIST_GAVE:
        hvem = st.text_input(
            "Mottaker (valgfritt)",
            key=f"hist_mottaker_{row_key}_{nonce}",
        ).strip()
    else:
        st.warning("Kastet verk blir stående i arkivet med historikk, men merkes som kastet.")
        confirm = st.checkbox(
            "Jeg bekrefter at verket er kastet",
            key=f"hist_kastet_ok_{row_key}_{nonce}",
        )
        if not confirm:
            st.caption("Huk av bekreftelsen før du lagrer.")

    notat = st.text_input("Kort notat (valgfritt)", key=f"hist_notat_{row_key}_{nonce}").strip()

    if st.button("Lagre hendelse", type="primary", key=f"hist_save_{row_key}_{nonce}"):
        if kind == schema.HIST_KASTET and not confirm:
            st.warning("Bekreft at verket er kastet før hendelsen lagres.")
            return
        try:
            event = schema.history_event(
                kind,
                dato=dato.strftime("%Y-%m-%d") if dato else "",
                hvem=hvem,
                pris=pris,
                notat=notat,
            )
            updated = work.copy()
            idx = updated.index[pick]
            updated.at[idx, "Historikk"] = schema.append_history(row.get("Historikk"), event)
            for key, value in schema.sales_fields_from_event(event).items():
                updated.at[idx, key] = value
            updated = schema.ensure_schema(updated)
            conn.update(data=updated[schema.SCHEMA_COLUMNS])
            clear_cache()
            st.session_state[f"hist_nonce_{row_key}"] = nonce + 1
            st.session_state["galleri_flash"] = "Hendelsen er lagt inn i verkets historikk."
            st.rerun()
        except Exception as err:
            st.error(f"Kunne ikke lagre hendelsen: {err}")
