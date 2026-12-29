"""Felles datamodell for verk: kolonner, status, serier, tagger og historikk."""

from __future__ import annotations

import json
import re
from typing import Any

import pandas as pd

# Alle kolonner vi skriver til Sheets (rekkefølge = ark-rekkefølge).
# Nye felt legges bakerst slik at eksisterende ark får kolonnene uten å flytte gamle.
SCHEMA_COLUMNS: list[str] = [
    "Dato_Opprettet",
    "Ferdig_Dato",
    "Tittel",
    "Kunstner",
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
    "Serie",
    "Tagger",
    "Arbeidsstatus",
    "Historikk",
    "Kunstner_ID",
]

# Kanoniske statusverdier (norsk UI) — salgsstatus.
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

# Arbeidsstatus — verkets gang i atelieret, uavhengig av salgsstatus.
ARBEID_NY = "Ny"
ARBEID_UNDER_ARBEID = "Under arbeid"
ARBEID_FERDIG = "Ferdig"
ARBEID_ARKIVERT = "Arkivert"

ARBEIDSSTATUS_OPTIONS: list[str] = [
    ARBEID_NY,
    ARBEID_UNDER_ARBEID,
    ARBEID_FERDIG,
    ARBEID_ARKIVERT,
]

ARBEIDSSTATUS_ALIASES: dict[str, str] = {
    "ny": ARBEID_NY,
    "nytt": ARBEID_NY,
    "under arbeid": ARBEID_UNDER_ARBEID,
    "påbegynt": ARBEID_UNDER_ARBEID,
    "ferdig": ARBEID_FERDIG,
    "arkivert": ARBEID_ARKIVERT,
}

# Hendelsestyper i verkets historikk.
HIST_SOLGT = "solgt"
HIST_GAVE = "gave"
HIST_KASTET = "kastet"

HIST_TYPE_OPTIONS: list[str] = [HIST_SOLGT, HIST_GAVE, HIST_KASTET]

HIST_TYPE_LABELS: dict[str, str] = {
    HIST_SOLGT: "Solgt",
    HIST_GAVE: "Gave",
    HIST_KASTET: "Kastet",
}

HIST_TYPE_ALIASES: dict[str, str] = {
    "solgt": HIST_SOLGT,
    "salg": HIST_SOLGT,
    "gave": HIST_GAVE,
    "gitt bort": HIST_GAVE,
    "kastet": HIST_KASTET,
}

SERIE_NONE_LABEL = "Uten serie"

TYPE_PRESETS: list[str] = ["Akryl", "Olje", "Akvarell"]
TYPE_OTHER_LABEL = "Annet"


def _is_blank(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and pd.isna(value):
        return True
    if isinstance(value, str) and not value.strip():
        return True
    try:
        if pd.isna(value):
            return True
    except (TypeError, ValueError):
        pass
    return False


def normalize_status(value: object) -> str:
    """Returner kanonisk salgsstatus; ukjent verdi beholdes som streng."""
    if _is_blank(value):
        return STATUS_I_GALLERIET_TIL_SALGS
    text = str(value).strip()
    mapped = STATUS_ALIASES.get(text.lower())
    if mapped:
        return mapped
    for opt in STATUS_OPTIONS:
        if opt.lower() == text.lower():
            return opt
    return text


def normalize_arbeidsstatus(value: object) -> str:
    """Returner kanonisk arbeidsstatus. Tom verdi blir Ny."""
    if _is_blank(value):
        return ARBEID_NY
    text = str(value).strip()
    mapped = ARBEIDSSTATUS_ALIASES.get(text.lower())
    if mapped:
        return mapped
    for opt in ARBEIDSSTATUS_OPTIONS:
        if opt.lower() == text.lower():
            return opt
    return text


def normalize_serie(value: object) -> str:
    if _is_blank(value):
        return ""
    return str(value).strip()


def serie_label(value: object) -> str:
    text = normalize_serie(value)
    return text or SERIE_NONE_LABEL


def parse_tags(value: object) -> list[str]:
    """Frie stikkord fra kunstneren. Skilles med komma eller semikolon."""
    if _is_blank(value):
        return []
    if isinstance(value, (list, tuple)):
        raw_parts = [str(part) for part in value]
    else:
        raw_parts = re.split(r"[,;]", str(value))
    seen: set[str] = set()
    out: list[str] = []
    for part in raw_parts:
        tag = part.strip()
        if not tag:
            continue
        key = tag.casefold()
        if key in seen:
            continue
        seen.add(key)
        out.append(tag)
    return out


def format_tags(value: object) -> str:
    return ", ".join(parse_tags(value))


def tags_contain(value: object, needle: object) -> bool:
    if _is_blank(needle):
        return True
    want = str(needle).strip().casefold()
    return any(tag.casefold() == want for tag in parse_tags(value))


def unique_series(df: pd.DataFrame | None) -> list[str]:
    work = df if df is not None else pd.DataFrame()
    if work.empty or "Serie" not in work.columns:
        return []
    names = sorted(
        {normalize_serie(v) for v in work["Serie"].tolist() if normalize_serie(v)},
        key=str.casefold,
    )
    return names


def unique_tags(df: pd.DataFrame | None) -> list[str]:
    work = df if df is not None else pd.DataFrame()
    if work.empty or "Tagger" not in work.columns:
        return []
    found: dict[str, str] = {}
    for value in work["Tagger"].tolist():
        for tag in parse_tags(value):
            found.setdefault(tag.casefold(), tag)
    return [found[key] for key in sorted(found)]


def normalize_hist_type(value: object) -> str | None:
    if _is_blank(value):
        return None
    text = str(value).strip().lower()
    mapped = HIST_TYPE_ALIASES.get(text)
    if mapped:
        return mapped
    if text in HIST_TYPE_OPTIONS:
        return text
    return None


def _normalize_hist_date(value: object) -> str:
    if _is_blank(value):
        return ""
    text = str(value).strip()
    if len(text) >= 10 and text[4] == "-" and text[7] == "-":
        return text[:10]
    for fmt in ("%d.%m.%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return pd.to_datetime(text, format=fmt).strftime("%Y-%m-%d")
        except (ValueError, TypeError):
            continue
    try:
        return pd.to_datetime(text).strftime("%Y-%m-%d")
    except Exception:
        return text


def _normalize_hist_price(value: object) -> int | str:
    if _is_blank(value):
        return ""
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return ""


def normalize_history_event(raw: object) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    kind = normalize_hist_type(raw.get("type") or raw.get("Type"))
    if kind is None:
        return None
    event: dict[str, Any] = {
        "type": kind,
        "dato": _normalize_hist_date(raw.get("dato") or raw.get("Dato")),
        "hvem": "" if _is_blank(raw.get("hvem")) else str(raw.get("hvem")).strip(),
        "pris": _normalize_hist_price(raw.get("pris")),
        "notat": "" if _is_blank(raw.get("notat")) else str(raw.get("notat")).strip(),
    }
    if kind != HIST_SOLGT:
        event["pris"] = ""
    if kind == HIST_KASTET:
        event["hvem"] = event["hvem"]  # valgfri merknad om hvor/hvordan
    return event


def parse_history(value: object) -> list[dict[str, Any]]:
    if _is_blank(value):
        return []
    data: object = value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return []
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        return []
    events: list[dict[str, Any]] = []
    for item in data:
        event = normalize_history_event(item)
        if event is not None:
            events.append(event)
    return events


def format_history(events: object) -> str:
    parsed = events if isinstance(events, list) else parse_history(events)
    cleaned = []
    for item in parsed:
        event = normalize_history_event(item) if isinstance(item, dict) else None
        if event is not None:
            cleaned.append(event)
    return json.dumps(cleaned, ensure_ascii=False)


def format_history_line(event: dict[str, Any]) -> str:
    kind = event.get("type")
    dato = event.get("dato") or "uten dato"
    hvem = event.get("hvem") or ""
    pris = event.get("pris")
    notat = event.get("notat") or ""
    if kind == HIST_SOLGT:
        who = hvem or "ukjent kjøper"
        price = f"{int(pris):,}".replace(",", " ") if pris not in ("", None) else "ukjent pris"
        line = f"{dato} · Solgt til {who} for {price},-"
    elif kind == HIST_GAVE:
        who = hvem or "ukjent mottaker"
        line = f"{dato} · Gave til {who}"
    elif kind == HIST_KASTET:
        line = f"{dato} · Kastet"
        if hvem:
            line += f" ({hvem})"
    else:
        line = f"{dato} · {kind}"
    if notat:
        line += f" — {notat}"
    return line


def history_event(
    kind: object,
    *,
    dato: object,
    hvem: object = "",
    pris: object = "",
    notat: object = "",
) -> dict[str, Any]:
    event = normalize_history_event(
        {"type": kind, "dato": dato, "hvem": hvem, "pris": pris, "notat": notat}
    )
    if event is None:
        raise ValueError("Ukjent historikkhendelse.")
    if not event["dato"]:
        raise ValueError("Historikkhendelsen må ha en dato.")
    if event["type"] == HIST_SOLGT and not event["hvem"]:
        raise ValueError("Salg må ha kjøperens navn.")
    return event


def append_history(existing: object, event: dict[str, Any]) -> str:
    events = parse_history(existing)
    normalized = normalize_history_event(event)
    if normalized is None:
        raise ValueError("Ugyldig historikkhendelse.")
    events.append(normalized)
    return format_history(events)


def sales_fields_from_event(event: dict[str, Any]) -> dict[str, object]:
    """Hold salgsstatus og kjøper i takt med siste historikkhendelse."""
    kind = event.get("type")
    if kind == HIST_SOLGT:
        fields: dict[str, object] = {
            "Status": STATUS_SOLGT,
            "Kjøper": event.get("hvem") or "",
        }
        if event.get("pris") not in ("", None):
            fields["Pris"] = event["pris"]
        return fields
    if kind == HIST_GAVE:
        return {"Status": STATUS_GITT_BORT, "Kjøper": event.get("hvem") or ""}
    if kind == HIST_KASTET:
        return {"Status": STATUS_KASTET}
    return {}


def seed_history_from_status(
    *,
    status: object,
    buyer: object = "",
    price: object = "",
    dato: object = "",
    existing: object = "",
) -> str:
    """Hvis verket registreres som solgt/gave/kastet, legg inn første hendelse."""
    events = parse_history(existing)
    if events:
        return format_history(events)
    canon = normalize_status(status)
    date_text = _normalize_hist_date(dato)
    if not date_text:
        return format_history([])
    try:
        if canon == STATUS_SOLGT and not _is_blank(buyer):
            events.append(
                history_event(HIST_SOLGT, dato=date_text, hvem=buyer, pris=price)
            )
        elif canon == STATUS_GITT_BORT:
            events.append(history_event(HIST_GAVE, dato=date_text, hvem=buyer))
        elif canon == STATUS_KASTET:
            events.append(history_event(HIST_KASTET, dato=date_text))
    except ValueError:
        return format_history([])
    return format_history(events)


def ensure_schema(df: pd.DataFrame | None) -> pd.DataFrame:
    """Sørg for at DataFrame har alle kolonner; normaliser status, serier, tagger og historikk."""
    if df is None or df.empty:
        return pd.DataFrame(columns=SCHEMA_COLUMNS)

    out = df.copy()
    for col in SCHEMA_COLUMNS:
        if col not in out.columns:
            out[col] = ""
    extra = [c for c in out.columns if c not in SCHEMA_COLUMNS]
    out = out[SCHEMA_COLUMNS + extra]
    out["Status"] = out["Status"].map(normalize_status)
    out["Arbeidsstatus"] = out["Arbeidsstatus"].map(normalize_arbeidsstatus)
    out["Serie"] = out["Serie"].map(normalize_serie)
    out["Tagger"] = out["Tagger"].map(format_tags)
    out["Historikk"] = out["Historikk"].map(lambda v: format_history(parse_history(v)))
    for col, default in (
        ("Kunstner", ""),
        ("Kunstner_ID", ""),
        ("Vis_Paa_Startside", "ja"),
        ("Vis_Paa_Kunstnerside", "ja"),
        ("Vis_I_Nettbutikk", "ja"),
    ):
        if col in out.columns:
            out[col] = out[col].map(
                lambda v, d=default: d if _is_blank(v) else str(v).strip()
            )
    return out


def empty_row() -> dict[str, object]:
    row = {col: "" for col in SCHEMA_COLUMNS}
    row["Arbeidsstatus"] = ARBEID_NY
    row["Historikk"] = "[]"
    row["Vis_Paa_Startside"] = "ja"
    row["Vis_Paa_Kunstnerside"] = "ja"
    row["Vis_I_Nettbutikk"] = "ja"
    return row


def status_index(current: object) -> int:
    canon = normalize_status(current)
    try:
        return STATUS_OPTIONS.index(canon)
    except ValueError:
        return 0


def arbeidsstatus_index(current: object) -> int:
    canon = normalize_arbeidsstatus(current)
    try:
        return ARBEIDSSTATUS_OPTIONS.index(canon)
    except ValueError:
        return 0


def type_choice_index(current: object) -> tuple[int, str]:
    """Returner (preset-index inkl. Annet, fri tekst hvis Annet)."""
    text = "" if _is_blank(current) else str(current).strip()
    if not text:
        return 0, ""
    for i, preset in enumerate(TYPE_PRESETS):
        if preset.lower() == text.lower():
            return i, ""
    return len(TYPE_PRESETS), text  # Annet


def is_truthy(value: object, default: bool = False) -> bool:
    if _is_blank(value):
        return default
    text = str(value).strip().lower()
    return text in {"1", "true", "ja", "yes", "y", "on"}
