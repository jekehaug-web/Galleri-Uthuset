"""Atskillelse av kunstnerarkiv og registreringsregler."""

from __future__ import annotations

import pandas as pd

import galleri_schema as schema
import kunstner_arkiv as ka


def _work(title: str, artist: str, artist_id: str = "") -> dict:
    row = schema.empty_row()
    row["Tittel"] = title
    row["Kunstner"] = artist
    row["Kunstner_ID"] = artist_id
    row["Bilde_ID"] = f"local:{title}"
    return row


def test_legacy_works_stay_with_default_artist():
    df = pd.DataFrame(
        [
            _work("Hanne-verk", "Hanne", ""),
            _work("Kari-verk", "Kari", "kari1"),
        ]
    )
    hanne = {"id": "hanne", "navn": "Hanne", "legacy": "ja"}
    kari = {"id": "kari1", "navn": "Kari", "legacy": "nei"}
    hanne_titles = set(ka.works_for_artist(df, hanne)["Tittel"])
    kari_titles = set(ka.works_for_artist(df, kari)["Tittel"])
    assert hanne_titles == {"Hanne-verk"}
    assert kari_titles == {"Kari-verk"}


def test_merge_keeps_other_artists():
    full = pd.DataFrame(
        [
            _work("Hanne-verk", "Hanne", ""),
            _work("Kari-verk", "Kari", "kari1"),
        ]
    )
    kari = {"id": "kari1", "navn": "Kari", "legacy": "nei"}
    updated = pd.DataFrame([_work("Nytt Kari-verk", "Kari", "kari1")])
    merged = ka.merge_artist_works(full, updated, kari)
    titles = set(merged["Tittel"])
    assert "Hanne-verk" in titles
    assert "Nytt Kari-verk" in titles
    assert "Kari-verk" not in titles
    kari_only = ka.works_for_artist(merged, kari)
    assert set(kari_only["Tittel"]) == {"Nytt Kari-verk"}


def test_registration_requires_unique_email():
    artists = [
        {
            "id": "hanne",
            "navn": "Hanne",
            "epost": "",
            "opprettet": "2026-12-29",
            "legacy": "ja",
        }
    ]
    artist, error = ka.validate_registration("Kari", "kari@example.com", artists)
    assert error is None
    assert artist is not None
    artists.append(artist)
    again, error2 = ka.validate_registration("Kari 2", "KARI@example.com", artists)
    assert again is None
    assert error2 is not None
