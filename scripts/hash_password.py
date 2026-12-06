#!/usr/bin/env python3
"""Skriv ut en bcrypt-hash for [[galleri.users]] password_hash.

Passordet leses uten ekko og skrives ikke ut. Lim hashen inn i
Streamlit Secrets. Ikke legg den i git.

    python scripts/hash_password.py
"""

from __future__ import annotations

import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from galleri_access import hash_password  # noqa: E402


def _read_password() -> str:
    if sys.stdin.isatty():
        first = getpass.getpass("Passord: ")
        second = getpass.getpass("Gjenta passord: ")
        if first != second:
            print("Passordene er ikke like.", file=sys.stderr)
            raise SystemExit(1)
        return first
    return sys.stdin.readline().rstrip("\n")


def main() -> None:
    password = _read_password()
    try:
        digest = hash_password(password)
    except ValueError as err:
        print(str(err), file=sys.stderr)
        raise SystemExit(1) from err
    print(digest)
    print(
        "Lim hashen inn som password_hash i secrets. Ikke commit secrets.toml.",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
