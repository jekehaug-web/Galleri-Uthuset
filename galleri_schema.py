"""Felles datamodell for verk: kolonner, status, kunstnerfelt og type/teknikk."""

from __future__ import annotations

import pandas as pd

# Alle kolonner vi skriver til Sheets (rekkefølge = ark-rekkefølge).
# artist_id er stabil nøkkel (ikke visningsnavnet Kunstner). Dato_Solgt og
# Bilde_URL fra det gamle arket er ikke tatt inn her.
SCHEMA_COLUMNS: list[str] = [
    "Dato_Opprettet",
    "Ferdig_Dato",
    "Tittel",
    "Kunstner",
    "artist_id",
    "Type",
    "Størrelse",
    "Pris",
    "Status",
    "Vis_Paa_Startside",
    "Vis_Paa_Kunstnerside",
    "Vis_I_Nettbutikk",
    "Kjøper",
    "Bilde_ID",
    "Notater",
]

# Kanoniske statusverdier (norsk UI).
STATUS_I_GALLERIET_TIL_SALGS = "I galleriet til salgs"
STATUS_I_GALLERIET_IKKE_TIL_SALGS = "I galleriet men ikke til salgs"
STATUS_SOLGT = "Solgt"
STATUS_GITT_BORT = "Gitt bort"
STATUS_PRIVAT_EIE = "Privat eie"  # legacy / utenfor galleriet
STATUS_KASTET = "Kastet"

STATUS_OPTIONS: list[str] = [
    STATUS_I_GALLERIET_TIL_SALGS,
    STATUS_I_GALLERIET_IKKE_TIL_SALGS,
    STATUS_SOLGT,
    STATUS_GITT_BORT,
    STATUS_PRIVAT_EIE,
    STATUS_KASTET,
]

# Kartlegg gamle verdier fra «Registrer Verk» til nye kanoniske statuser.
STATUS_ALIASES: dict[str, str] = {
    "til salgs": STATUS_I_GALLERIET_TIL_SALGS,
    "til salg": STATUS_I_GALLERIET_TIL_SALGS,
    "i galleriet til salgs": STATUS_I_GALLERIET_TIL_SALGS,
    "i galleriet men ikke til salgs": STATUS_I_GALLERIET_IKKE_TIL_SALGS,
    "ikke til salgs": STATUS_I_GALLERIET_IKKE_TIL_SALGS,
    "solgt": STATUS_SOLGT,
    "gitt bort": STATUS_GITT_BORT,
    "gave": STATUS_GITT_BORT,
    "privat eie": STATUS_PRIVAT_EIE,
    "i eie": STATUS_PRIVAT_EIE,
    "kastet": STATUS_KASTET,
}

TYPE_PRESETS: list[str] = ["Akryl", "Olje", "Akvarell"]
TYPE_OTHER_LABEL = "Annet"


def normalize_status(value: object) -> str:
    """Returner kanonisk status; ukjent verdi beholdes som streng."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return STATUS_I_GALLERIET_TIL_SALGS
    text = str(value).strip()
    if not text:
        return STATUS_I_GALLERIET_TIL_SALGS
    mapped = STATUS_ALIASES.get(text.lower())
    if mapped:
        return mapped
    # Allerede kanonisk?
    for opt in STATUS_OPTIONS:
        if opt.lower() == text.lower():
            return opt
    return text


def ensure_schema(df: pd.DataFrame | None) -> pd.DataFrame:
    """Sørg for at DataFrame har alle kolonner; normaliser Status."""
    if df is None or df.empty:
        return pd.DataFrame(columns=SCHEMA_COLUMNS)

    out = df.copy()
    for col in SCHEMA_COLUMNS:
        if col not in out.columns:
            out[col] = ""
    # Behold eventuelle ekstra kolonner bakerst (fremtidssikkert)
    extra = [c for c in out.columns if c not in SCHEMA_COLUMNS]
    out = out[SCHEMA_COLUMNS + extra]
    out["Status"] = out["Status"].map(normalize_status)
    for col, default in (
        ("Kunstner", ""),
        ("Vis_Paa_Startside", "ja"),
        ("Vis_Paa_Kunstnerside", "ja"),
        ("Vis_I_Nettbutikk", "ja"),
    ):
        if col in out.columns:
            out[col] = out[col].map(
                lambda v: default
                if v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() == ""
                else str(v).strip()
            )
    return out


def empty_row() -> dict[str, object]:
    return {col: "" for col in SCHEMA_COLUMNS}


def status_index(current: object) -> int:
    canon = normalize_status(current)
    try:
        return STATUS_OPTIONS.index(canon)
    except ValueError:
        return 0


def type_choice_index(current: object) -> tuple[int, str]:
    """Returner (preset-index inkl. Annet, fri tekst hvis Annet)."""
    text = "" if current is None or (isinstance(current, float) and pd.isna(current)) else str(current).strip()
    if not text:
        return 0, ""
    for i, preset in enumerate(TYPE_PRESETS):
        if preset.lower() == text.lower():
            return i, ""
    return len(TYPE_PRESETS), text  # Annet


def is_truthy(value: object, default: bool = False) -> bool:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return default
    text = str(value).strip().lower()
    if not text:
        return default
    return text in {"1", "true", "ja", "yes", "y", "on"}
