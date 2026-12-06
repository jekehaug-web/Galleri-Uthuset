"""Roller, passordhash og artist_id — uten Streamlit og uten Google."""

from __future__ import annotations

import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

import galleri_access as access
import galleri_schema as schema

KUNSTNER_PASS = "kunstner-pass-1"
ADMIN_PASS = "admin-pass-123"
ANNEN_PASS = "annen-kunstner"


def _hash(password: str) -> str:
    return access.hash_password(password, rounds=4)


class AccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.kunstner_hash = _hash(KUNSTNER_PASS)
        cls.admin_hash = _hash(ADMIN_PASS)
        cls.annen_hash = _hash(ANNEN_PASS)

    def _secrets(self, **overrides) -> dict:
        data = {
            "galleri": {
                "default_artist_id": "hanne",
                "auth": {
                    "allowed_emails": ["jensenham@gmail.com", "johnny@example.com"],
                },
                "users": [
                    {
                        "email": "jensenham@gmail.com",
                        "rolle": "kunstner",
                        "artist_id": "hanne",
                        "navn": "Hanne",
                        "password_hash": self.kunstner_hash,
                    },
                    {
                        "email": "johnny@example.com",
                        "rolle": "admin",
                        "artist_id": "",
                        "navn": "Johnny",
                        "password_hash": self.admin_hash,
                    },
                ],
            }
        }
        data["galleri"].update(overrides)
        return data

    def test_bcrypt_roundtrip_and_rejects_plaintext(self) -> None:
        digest = self.kunstner_hash
        self.assertTrue(access.is_bcrypt_hash(digest))
        self.assertTrue(access.verify_password(KUNSTNER_PASS, digest))
        self.assertFalse(access.verify_password("feil-passord", digest))
        self.assertFalse(access.verify_password("", digest))
        self.assertFalse(access.is_bcrypt_hash("bytt-meg"))
        self.assertFalse(access.verify_password(KUNSTNER_PASS, KUNSTNER_PASS))
        sha = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        self.assertFalse(access.verify_password("", sha))
        with self.assertRaises(ValueError):
            access.hash_password("kort")

    def test_password_login_roles(self) -> None:
        directory = access.load_directory(self._secrets())
        kunstner = access.authenticate_password(
            directory, "JensenHam@gmail.com", KUNSTNER_PASS
        )
        self.assertEqual(kunstner.error_code, "ok")
        assert kunstner.user is not None
        self.assertEqual(kunstner.user.role, access.ROLE_KUNSTNER)
        self.assertEqual(kunstner.user.artist_id, "hanne")
        self.assertTrue(access.can_access_workspace(kunstner.user))

        admin = access.authenticate_password(directory, "johnny@example.com", ADMIN_PASS)
        assert admin.user is not None
        self.assertEqual(admin.user.role, access.ROLE_ADMIN)
        self.assertEqual(admin.user.artist_id, "")
        self.assertTrue(access.can_access_workspace(admin.user))

        bad = access.authenticate_password(directory, "jensenham@gmail.com", "feil-passord-xyz")
        self.assertIsNone(bad.user)
        self.assertEqual(bad.error_code, "bad_credentials")
        self.assertEqual(access.denial_message(bad), "Feil e-post eller passord.")

    def test_allowed_emails_blocks_password_and_google(self) -> None:
        directory = access.load_directory(self._secrets())
        outsider = access.authenticate_password(directory, "noen@example.com", KUNSTNER_PASS)
        self.assertIsNone(outsider.user)

        # Riktig passord, men e-posten er tatt ut av listen.
        narrowed = access.load_directory(
            self._secrets(auth={"allowed_emails": ["johnny@example.com"]})
        )
        blocked = access.authenticate_password(narrowed, "jensenham@gmail.com", KUNSTNER_PASS)
        self.assertIsNone(blocked.user)
        self.assertEqual(blocked.error_code, "not_allowed")
        self.assertNotIn("allowed_emails", access.denial_message(blocked))

        google = access.authorize_email(narrowed, "jensenham@gmail.com")
        self.assertEqual(google.error_code, "not_allowed")
        self.assertIn("allowed_emails", access.denial_message(google, email="jensenham@gmail.com", google=True))

        empty = access.load_directory(self._secrets(auth={"allowed_emails": []}))
        self.assertIsNone(access.authorize_email(empty, "johnny@example.com").user)

    def test_google_needs_user_record(self) -> None:
        directory = access.load_directory(self._secrets())
        ok = access.authorize_email(directory, "johnny@example.com")
        assert ok.user is not None
        self.assertEqual(ok.user.role, access.ROLE_ADMIN)

        missing = access.authorize_email(directory, "ukjent@example.com")
        # Ikke i allowed_emails, så det feiler før brukeroppslag.
        self.assertEqual(missing.error_code, "not_allowed")

        wider = access.load_directory(
            self._secrets(
                auth={"allowed_emails": ["jensenham@gmail.com", "johnny@example.com", "ny@example.com"]}
            )
        )
        unknown = access.authorize_email(wider, "ny@example.com")
        self.assertEqual(unknown.error_code, "no_such_user")
        self.assertIn("galleri.users", access.denial_message(unknown, email="ny@example.com", google=True))

    def test_inactive_and_kunstner_without_artist_id(self) -> None:
        secrets = self._secrets()
        secrets["galleri"]["users"] = [
            {
                "email": "jensenham@gmail.com",
                "rolle": "kunstner",
                "artist_id": "",
                "password_hash": self.kunstner_hash,
                "aktiv": True,
            },
            {
                "email": "johnny@example.com",
                "rolle": "administrator",
                "aktiv": "nei",
                "password_hash": self.admin_hash,
            },
            {
                "email": "gjest@example.com",
                "rolle": "besøkende",
                "password_hash": self.admin_hash,
            },
        ]
        secrets["galleri"]["auth"] = {
            "allowed_emails": "jensenham@gmail.com, johnny@example.com, gjest@example.com"
        }
        directory = access.load_directory(secrets)
        emails = [user.email for user in directory.users]
        self.assertNotIn("gjest@example.com", emails)
        self.assertEqual(access.authorize_email(directory, "jensenham@gmail.com").error_code, "missing_artist")
        self.assertEqual(access.authorize_email(directory, "johnny@example.com").error_code, "inactive")
        self.assertFalse(access.can_access_workspace(None))
        self.assertEqual(access.role_label(access.ROLE_BESOKER), "besøkende")

    def test_users_from_mapping_and_first_email_wins(self) -> None:
        secrets = {
            "galleri": {
                "auth": {"allowed_emails": ["jensenham@gmail.com"]},
                "users": {
                    "forste": {
                        "email": "jensenham@gmail.com",
                        "role": "kunstner",
                        "artist_id": "hanne",
                        "navn": "Første",
                        "password_hash": self.kunstner_hash,
                    },
                    "andre": {
                        "email": "jensenham@gmail.com",
                        "role": "admin",
                        "navn": "Andre",
                        "password_hash": self.admin_hash,
                    },
                },
            }
        }
        directory = access.load_directory(secrets)
        self.assertEqual(len(directory.users), 1)
        self.assertEqual(directory.users[0].navn, "Første")
        self.assertEqual(directory.users[0].role, access.ROLE_KUNSTNER)

    def test_artist_scope_is_id_not_name(self) -> None:
        secrets = self._secrets()
        secrets["galleri"]["default_artist_id"] = "hanne"
        secrets["galleri"]["artists"] = {
            "hanne": {"navn": "Hanne Jensen", "epost": "jensenham@gmail.com"},
            "ada": {"artist_id": "ada", "navn": "Ada"},
        }
        secrets["galleri"]["users"].append(
            {
                "email": "ada@example.com",
                "rolle": "kunstner",
                "artist_id": "ada",
                "navn": "Ada",
                "password_hash": self.annen_hash,
            }
        )
        secrets["galleri"]["auth"]["allowed_emails"].append("ada@example.com")
        directory = access.load_directory(secrets)
        hanne = access.find_user(directory, "jensenham@gmail.com")
        ada = access.find_user(directory, "ada@example.com")
        admin = access.find_user(directory, "johnny@example.com")
        assert hanne and ada and admin

        self.assertTrue(access.can_edit_artwork(hanne, "hanne", default_artist_id="hanne"))
        self.assertFalse(access.can_edit_artwork(hanne, "ada", default_artist_id="hanne"))
        self.assertTrue(access.can_edit_artwork(hanne, "", default_artist_id="hanne"))
        self.assertTrue(access.can_edit_artwork(hanne, None, default_artist_id="hanne"))
        self.assertFalse(access.can_edit_artwork(ada, "", default_artist_id="hanne"))
        self.assertFalse(access.can_edit_artwork(ada, "hanne", default_artist_id="hanne"))
        self.assertTrue(access.can_edit_artwork(ada, "ada", default_artist_id="hanne"))
        self.assertTrue(access.can_edit_artwork(admin, "ada", default_artist_id="hanne"))
        self.assertTrue(access.can_edit_artwork(admin, "", default_artist_id="hanne"))
        self.assertFalse(access.can_edit_artwork(None, "hanne", default_artist_id="hanne"))

        frame = pd.DataFrame(
            [
                {"Tittel": "Uten id", "artist_id": "", "Pris": 1},
                {"Tittel": "Hannes", "artist_id": "hanne", "Pris": 2},
                {"Tittel": "Adas", "artist_id": "ada", "Pris": 3},
            ]
        )
        hanne_rows = access.filter_dataframe(frame, hanne, default_artist_id="hanne")
        self.assertEqual(set(hanne_rows["Tittel"]), {"Uten id", "Hannes"})
        ada_rows = access.filter_dataframe(frame, ada, default_artist_id="hanne")
        self.assertEqual(list(ada_rows["Tittel"]), ["Adas"])
        admin_rows = access.filter_dataframe(frame, admin, default_artist_id="hanne")
        self.assertEqual(len(admin_rows), 3)

        # Navnet i config kan endres uten at tilgangen følger visningsnavnet.
        self.assertEqual(access.artist_display_name(directory, "hanne"), "Hanne Jensen")
        locked = access.assign_artist(
            {"Tittel": "Nytt", "Kunstner": "Ada"},
            actor=hanne,
            directory=directory,
            chosen_artist_id="ada",
        )
        self.assertEqual(locked["artist_id"], "hanne")
        self.assertEqual(locked["Kunstner"], "Hanne Jensen")

        admin_choice = access.assign_artist(
            {"Tittel": "Annet", "Kunstner": "Signert Ada"},
            actor=admin,
            directory=directory,
            chosen_artist_id="ada",
        )
        self.assertEqual(admin_choice["artist_id"], "ada")
        self.assertEqual(admin_choice["Kunstner"], "Signert Ada")

    def test_default_artist_comes_from_config(self) -> None:
        directory = access.load_directory({"galleri": {}})
        self.assertEqual(directory.default_artist_id, access.DEFAULT_ARTIST_ID)
        self.assertIn("hanne", directory.artists)
        self.assertEqual(directory.artists["hanne"].epost, "jensenham@gmail.com")
        self.assertEqual(directory.users, ())
        self.assertFalse(access.password_method_configured(directory))

    def test_plaintext_secret_does_not_authenticate(self) -> None:
        secrets = {
            "galleri": {
                "auth": {
                    "password": "bytt-meg",
                    "allowed_emails": ["jensenham@gmail.com"],
                },
                "users": [
                    {
                        "email": "jensenham@gmail.com",
                        "rolle": "kunstner",
                        "artist_id": "hanne",
                        "password_hash": "bytt-meg",
                    }
                ],
            }
        }
        directory = access.load_directory(secrets)
        self.assertFalse(access.password_method_configured(directory))
        result = access.authenticate_password(directory, "jensenham@gmail.com", "bytt-meg")
        self.assertIsNone(result.user)

    def test_schema_adds_artist_id_without_other_new_columns(self) -> None:
        frame = pd.DataFrame([{"Tittel": "Båt", "Kunstner": "Hanne", "Pris": 100}])
        ensured = schema.ensure_schema(frame)
        self.assertIn("artist_id", ensured.columns)
        self.assertEqual(ensured.loc[0, "artist_id"], "")
        self.assertNotIn("Dato_Solgt", schema.SCHEMA_COLUMNS)
        self.assertIn("Bilde_ID", schema.SCHEMA_COLUMNS)
        self.assertNotIn("Bilde_URL", schema.SCHEMA_COLUMNS)
        self.assertEqual(schema.SCHEMA_COLUMNS[schema.SCHEMA_COLUMNS.index("Kunstner") + 1], "artist_id")


class TemplateTests(unittest.TestCase):
    def test_templates_have_roles_and_no_plaintext_password(self) -> None:
        example = tomllib.loads((ROOT / ".streamlit/secrets.toml.example").read_text(encoding="utf-8"))
        login = tomllib.loads(
            (ROOT / ".streamlit/secrets-paalogging.eksempel.toml").read_text(encoding="utf-8")
        )
        for data in (example, login):
            users = data["galleri"]["users"]
            emails = {user["email"] for user in users}
            self.assertIn("jensenham@gmail.com", emails)
            roles = {user["rolle"] for user in users}
            self.assertEqual(roles, {"kunstner", "admin"})
            self.assertIn("jensenham@gmail.com", data["galleri"]["auth"]["allowed_emails"])
            self.assertNotIn("password", data["galleri"]["auth"])
            for user in users:
                self.assertFalse(access.is_bcrypt_hash(user["password_hash"]))
                for guess in ("password", "bytt-meg", "hanne", "secret", "LIM-INN-BCRYPT-HASH"):
                    self.assertFalse(access.verify_password(guess, user["password_hash"]))
        self.assertEqual(example["galleri"]["default_artist_id"], "hanne")

        theme = (ROOT / ".streamlit/config.toml").read_text(encoding="utf-8")
        self.assertIn('base = "light"', theme)
        self.assertIn('backgroundColor = "#f7f4ef"', theme)
        self.assertNotIn("#0f172a", theme)
        self.assertNotIn("#d946ef", theme)


if __name__ == "__main__":
    unittest.main()
