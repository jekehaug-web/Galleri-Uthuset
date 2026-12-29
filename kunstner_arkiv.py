"""Registrering av kunstnere og atskilte arkiv — etter innlogging."""

from __future__ import annotations

import datetime as dt
import json
import re
import uuid
from typing import Any

import pandas as pd
import streamlit as st

import drive_auth as da
import galleri_schema as schema

SESSION_ARTIST_KEY = "galleri_kunstner_id"
LOCAL_ARTISTS_PATH = da.STREAMLIT_DIR / "kunstnere_local.json"
ARTISTS_SHEET = "Kunstnere"
ARTIST_COLUMNS = ["id", "navn", "epost", "opprettet", "legacy"]
DEFAULT_ARTIST_ID = "hanne"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _blank(value: object) -> bool:
    return schema._is_blank(value)


def normalize_email(value: object) -> str:
    if _blank(value):
        return ""
    return str(value).strip().lower()


def normalize_name(value: object) -> str:
    if _blank(value):
        return ""
    return str(value).strip()


def is_legacy_artist(artist: dict[str, Any] | None) -> bool:
    if not artist:
        return False
    if str(artist.get("id") or "").strip() == DEFAULT_ARTIST_ID:
        return True
    return schema.is_truthy(artist.get("legacy"), default=False)


def _artist_record(
    *,
    artist_id: str,
    navn: str,
    epost: str = "",
    opprettet: str = "",
    legacy: bool = False,
) -> dict[str, str]:
    return {
        "id": artist_id,
        "navn": navn,
        "epost": normalize_email(epost),
        "opprettet": opprettet or dt.date.today().strftime("%Y-%m-%d"),
        "legacy": "ja" if legacy else "nei",
    }


def infer_default_name(works_df: pd.DataFrame | None) -> str:
    work = schema.ensure_schema(works_df)
    if work.empty or "Kunstner" not in work.columns:
        return "Hanne"
    names = [normalize_name(v) for v in work["Kunstner"].tolist() if normalize_name(v)]
    if not names:
        return "Hanne"
    counts: dict[str, int] = {}
    for name in names:
        counts[name] = counts.get(name, 0) + 1
    return sorted(counts.items(), key=lambda item: (-item[1], item[0].casefold()))[0][0]


def _normalize_artist_row(raw: dict[str, Any]) -> dict[str, str] | None:
    artist_id = "" if _blank(raw.get("id")) else str(raw.get("id")).strip()
    navn = normalize_name(raw.get("navn") or raw.get("Navn"))
    if not artist_id or not navn:
        return None
    return _artist_record(
        artist_id=artist_id,
        navn=navn,
        epost=raw.get("epost") or raw.get("Epost") or "",
        opprettet="" if _blank(raw.get("opprettet")) else str(raw.get("opprettet")).strip()[:10],
        legacy=schema.is_truthy(raw.get("legacy"), default=artist_id == DEFAULT_ARTIST_ID),
    )


def load_local_artists() -> list[dict[str, str]]:
    if not LOCAL_ARTISTS_PATH.exists():
        return []
    try:
        raw = json.loads(LOCAL_ARTISTS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []
    if not isinstance(raw, list):
        return []
    out: list[dict[str, str]] = []
    for item in raw:
        if isinstance(item, dict):
            row = _normalize_artist_row(item)
            if row:
                out.append(row)
    return out


def save_local_artists(artists: list[dict[str, str]]) -> None:
    da.STREAMLIT_DIR.mkdir(parents=True, exist_ok=True)
    payload = [{col: artist.get(col, "") for col in ARTIST_COLUMNS} for artist in artists]
    LOCAL_ARTISTS_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _load_from_sheets(conn) -> list[dict[str, str]]:
    if conn is None:
        return []
    try:
        df = conn.read(worksheet=ARTISTS_SHEET, ttl=0)
    except Exception:
        return []
    if df is None or getattr(df, "empty", True):
        return []
    out: list[dict[str, str]] = []
    for _, row in df.iterrows():
        parsed = _normalize_artist_row({col: row.get(col) for col in df.columns})
        if parsed:
            out.append(parsed)
    return out


def _save_to_sheets(conn, artists: list[dict[str, str]]) -> bool:
    if conn is None:
        return False
    df = pd.DataFrame([{col: artist.get(col, "") for col in ARTIST_COLUMNS} for artist in artists])
    try:
        conn.update(worksheet=ARTISTS_SHEET, data=df)
        return True
    except Exception:
        pass
    try:
        conn.create(worksheet=ARTISTS_SHEET, data=df)
        return True
    except Exception:
        pass
    try:
        conn.clear(worksheet=ARTISTS_SHEET)
        conn.update(worksheet=ARTISTS_SHEET, data=df)
        return True
    except Exception:
        return False


def load_artists(sheets_conn=None) -> list[dict[str, str]]:
    from_sheets = _load_from_sheets(sheets_conn)
    if from_sheets:
        return from_sheets
    return load_local_artists()


def save_artists(artists: list[dict[str, str]], sheets_conn=None) -> None:
    save_local_artists(artists)
    _save_to_sheets(sheets_conn, artists)


def find_artist(artists: list[dict[str, str]], artist_id: object) -> dict[str, str] | None:
    want = "" if _blank(artist_id) else str(artist_id).strip()
    if not want:
        return None
    for artist in artists:
        if artist.get("id") == want:
            return artist
    return None


def find_artist_by_email(artists: list[dict[str, str]], email: object) -> dict[str, str] | None:
    want = normalize_email(email)
    if not want:
        return None
    for artist in artists:
        if normalize_email(artist.get("epost")) == want:
            return artist
    return None


def default_artist(artists: list[dict[str, str]]) -> dict[str, str] | None:
    found = find_artist(artists, DEFAULT_ARTIST_ID)
    if found:
        return found
    for artist in artists:
        if is_legacy_artist(artist):
            return artist
    return artists[0] if artists else None


def ensure_default_artist(
    sheets_conn=None,
    works_df: pd.DataFrame | None = None,
) -> list[dict[str, str]]:
    """Sørg for at eksisterende Hanne-arkiv har en eier."""
    artists = load_artists(sheets_conn)
    if default_artist(artists) is not None:
        return artists
    created = _artist_record(
        artist_id=DEFAULT_ARTIST_ID,
        navn=infer_default_name(works_df),
        legacy=True,
    )
    artists = [created]
    save_artists(artists, sheets_conn)
    return artists


def validate_registration(
    navn: object,
    epost: object,
    artists: list[dict[str, str]],
) -> tuple[dict[str, str] | None, str | None]:
    name = normalize_name(navn)
    email = normalize_email(epost)
    if not name:
        return None, "Skriv inn navnet ditt."
    if not email:
        return None, "Skriv inn e-post, slik at arkivet ditt holdes atskilt."
    if not EMAIL_RE.match(email):
        return None, "E-postadressen ser ikke riktig ut."
    if find_artist_by_email(artists, email):
        return None, "Denne e-posten er allerede registrert. Åpne arkivet med e-posten under."
    artist = _artist_record(
        artist_id=uuid.uuid4().hex[:12],
        navn=name,
        epost=email,
        legacy=False,
    )
    return artist, None


def register_artist(
    navn: object,
    epost: object,
    *,
    sheets_conn=None,
    works_df: pd.DataFrame | None = None,
) -> tuple[dict[str, str] | None, str | None]:
    artists = ensure_default_artist(sheets_conn, works_df)
    artist, error = validate_registration(navn, epost, artists)
    if error or artist is None:
        return None, error
    artists.append(artist)
    save_artists(artists, sheets_conn)
    return artist, None


def _kunstner_ids(df: pd.DataFrame) -> pd.Series:
    if "Kunstner_ID" not in df.columns:
        return pd.Series([""] * len(df), index=df.index)
    return df["Kunstner_ID"].map(lambda v: "" if _blank(v) else str(v).strip())


def works_for_artist(df: pd.DataFrame | None, artist: dict[str, Any]) -> pd.DataFrame:
    work = schema.ensure_schema(df)
    if work.empty:
        return work
    ids = _kunstner_ids(work)
    artist_id = str(artist.get("id") or "").strip()
    if is_legacy_artist(artist):
        mask = (ids == artist_id) | (ids == "")
    else:
        mask = ids == artist_id
    return work.loc[mask].copy()


def merge_artist_works(
    full_df: pd.DataFrame | None,
    artist_df: pd.DataFrame | None,
    artist: dict[str, Any],
) -> pd.DataFrame:
    full = schema.ensure_schema(full_df)
    mine = schema.ensure_schema(artist_df).copy()
    artist_id = str(artist.get("id") or "").strip()
    if not mine.empty:
        mine["Kunstner_ID"] = artist_id
        if "Kunstner" in mine.columns:
            fallback = normalize_name(artist.get("navn"))
            mine["Kunstner"] = mine["Kunstner"].map(
                lambda v: fallback if _blank(v) else str(v).strip()
            )
    if full.empty:
        others = full
    else:
        ids = _kunstner_ids(full)
        if is_legacy_artist(artist):
            others = full.loc[~((ids == artist_id) | (ids == ""))].copy()
        else:
            others = full.loc[ids != artist_id].copy()
    if others.empty:
        merged = mine
    elif mine.empty:
        merged = others
    else:
        merged = pd.concat([others, mine], ignore_index=True)
    return schema.ensure_schema(merged)


def _is_works_worksheet(worksheet: object) -> bool:
    if worksheet is None:
        return True
    text = str(worksheet).strip()
    return text in {"", "Sheet1", "Ark1"}


class ArtistScopedConnection:
    """Les/skriv bare innlogget kunstners verk; andre ark går uendret videre."""

    def __init__(self, inner, artist: dict[str, Any]):
        self.inner = inner
        self.artist = artist

    def read(self, worksheet=None, ttl=0):
        if not _is_works_worksheet(worksheet):
            return self.inner.read(worksheet=worksheet, ttl=ttl)
        raw = self.inner.read(ttl=ttl)
        return works_for_artist(raw, self.artist)

    def update(self, data=None, worksheet=None, **kwargs):
        payload = data if data is not None else kwargs.get("data")
        if not _is_works_worksheet(worksheet):
            return self.inner.update(data=payload, worksheet=worksheet, **kwargs)
        if payload is None:
            raise ValueError("Mangler data til lagring.")
        full = self.inner.read(ttl=0)
        merged = merge_artist_works(full, payload if isinstance(payload, pd.DataFrame) else pd.DataFrame(payload), self.artist)
        return self.inner.update(data=merged[schema.SCHEMA_COLUMNS], worksheet=worksheet)

    def create(self, data=None, worksheet=None, **kwargs):
        payload = data if data is not None else kwargs.get("data")
        if not _is_works_worksheet(worksheet):
            create = getattr(self.inner, "create", None)
            if callable(create):
                return create(data=payload, worksheet=worksheet, **kwargs)
        return self.update(data=payload, worksheet=worksheet)

    def clear(self, worksheet=None):
        if not _is_works_worksheet(worksheet):
            clear = getattr(self.inner, "clear", None)
            if callable(clear):
                return clear(worksheet=worksheet)
            return None
        return self.update(data=schema.ensure_schema(None), worksheet=worksheet)


def set_current_artist(artist: dict[str, Any]) -> None:
    st.session_state[SESSION_ARTIST_KEY] = str(artist.get("id") or "")


def clear_current_artist() -> None:
    st.session_state.pop(SESSION_ARTIST_KEY, None)


def current_artist(sheets_conn=None, works_df: pd.DataFrame | None = None) -> dict[str, str] | None:
    artists = ensure_default_artist(sheets_conn, works_df)
    return find_artist(artists, st.session_state.get(SESSION_ARTIST_KEY))


def render_artist_chip(artist: dict[str, Any]) -> None:
    navn = normalize_name(artist.get("navn")) or "Kunstner"
    epost = normalize_email(artist.get("epost"))
    cols = st.columns([6, 2])
    with cols[0]:
        if epost:
            st.caption(f"Arkiv · {navn} · {epost}")
        else:
            st.caption(f"Arkiv · {navn}")
    with cols[1]:
        if st.button("Bytt kunstner", use_container_width=True, key="bytt_kunstner"):
            clear_current_artist()
            st.rerun()


def render_post_login_artist_gate(
    *,
    sheets_conn=None,
    works_df: pd.DataFrame | None = None,
) -> dict[str, str] | None:
    """
    Etter innlogging: velg eksisterende arkiv eller registrer ny kunstner.
    Returnerer kunstner når arkivet er valgt, ellers None (skjermen er tegnet).
    """
    artists = ensure_default_artist(sheets_conn, works_df)
    chosen = current_artist(sheets_conn, works_df)
    if chosen is not None:
        return chosen

    existing = default_artist(artists)
    existing_name = normalize_name(existing.get("navn") if existing else "") or "Hanne"

    st.markdown('<div class="gu-section-label">Etter innlogging</div>', unsafe_allow_html=True)
    st.subheader("Ditt arkiv")
    st.markdown(
        """
<div class="gu-register-card">
  <p>Du er logget inn. Velg det eksisterende arkivet, eller registrer en ny kunstner.
  Hver kunstner får sitt eget arkiv — verk blandes ikke.</p>
</div>
        """,
        unsafe_allow_html=True,
    )

    if existing is not None:
        if st.button(
            f"Åpne eksisterende arkiv ({existing_name})",
            type="primary",
            use_container_width=True,
            key="aapne_eksisterende_arkiv",
        ):
            set_current_artist(existing)
            st.rerun()

    st.markdown("### Registrer ny kunstner")
    st.caption("Kort skjema: navn og e-post. Deretter åpnes et tomt, eget arkiv.")
    with st.form("registrer_kunstner"):
        navn = st.text_input("Navn", placeholder="Ditt kunstnernavn")
        epost = st.text_input("E-post", placeholder="deg@example.com")
        submitted = st.form_submit_button("Opprett arkiv", type="primary")
        if submitted:
            artist, error = register_artist(
                navn,
                epost,
                sheets_conn=sheets_conn,
                works_df=works_df,
            )
            if error:
                st.error(error)
            elif artist is not None:
                set_current_artist(artist)
                st.rerun()

    with st.expander("Har du allerede registrert deg?", expanded=False):
        with st.form("aapne_med_epost"):
            known = st.text_input("E-post", key="kjent_kunstner_epost")
            open_existing = st.form_submit_button("Åpne mitt arkiv")
            if open_existing:
                found = find_artist_by_email(load_artists(sheets_conn), known)
                if found is None:
                    st.error("Fant ingen kunstner med den e-posten.")
                else:
                    set_current_artist(found)
                    st.rerun()
    return None
