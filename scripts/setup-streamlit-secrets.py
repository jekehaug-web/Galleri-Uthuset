import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_KEY = ROOT / ".secrets" / "service-account.json"
LEGACY_KEY = (
    Path.home()
    / "OneDrive"
    / "Documents"
    / "Utviklingsprosjekter"
    / "galleriuthuset-2fe5c0104c73.json"
)
DEFAULT_SPREADSHEET_ID = "17yjqWWSWFzdAUAo5Aidk-EqA6q9t6oMymglEOiVCIK0"
OUT_DIR = ROOT / ".streamlit"
OUT_FILE = OUT_DIR / "secrets.toml"
CLOUD_COPY = OUT_DIR / "secrets-for-streamlit-cloud.toml"

def to_toml_value(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    if "\n" in value:
        return '"""' + value + '"""'
    return f'"{escaped}"'


def main() -> None:
    key_path = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if key_path is None:
        key_path = DEFAULT_KEY if DEFAULT_KEY.exists() else LEGACY_KEY
    spreadsheet_id = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_SPREADSHEET_ID

    if not key_path.exists():
        print(f"Fant ikke nøkkelfil: {key_path}")
        sys.exit(1)

    info = json.loads(key_path.read_text(encoding="utf-8"))
    spreadsheet_url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"

    lines = [
        "# Generert av scripts/setup-streamlit-secrets.py — ikke commit til git",
        "",
        "[connections.gsheets]",
        f"spreadsheet = {to_toml_value(spreadsheet_url)}",
        f"type = {to_toml_value(info['type'])}",
        f"project_id = {to_toml_value(info['project_id'])}",
        f"private_key_id = {to_toml_value(info['private_key_id'])}",
        f"private_key = {to_toml_value(info['private_key'])}",
        f"client_email = {to_toml_value(info['client_email'])}",
        f"client_id = {to_toml_value(info['client_id'])}",
        f"auth_uri = {to_toml_value(info['auth_uri'])}",
        f"token_uri = {to_toml_value(info['token_uri'])}",
        f"auth_provider_x509_cert_url = {to_toml_value(info['auth_provider_x509_cert_url'])}",
        f"client_x509_cert_url = {to_toml_value(info['client_x509_cert_url'])}",
        "",
        "[galleri]",
        'drive_folder_id = "1jeRkZ9vFOAJs3CtJkdXM3J9hlwQtxudJ"',
    ]

    content = "\n".join(lines) + "\n"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(content, encoding="utf-8")
    CLOUD_COPY.write_text(content, encoding="utf-8")

    print(f"Skrev {OUT_FILE}")
    print(f"Kopi for Streamlit Cloud: {CLOUD_COPY}")
    print(f"Spreadsheet: {spreadsheet_url}")
    print(f"Service account: {info['client_email']}")


if __name__ == "__main__":
    main()
