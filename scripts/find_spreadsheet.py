import json
from pathlib import Path

from google.oauth2 import service_account
from googleapiclient.discovery import build

ROOT = Path(__file__).resolve().parents[1]
KEY = ROOT / ".secrets" / "service-account.json"
LEGACY_KEY = (
    Path.home()
    / "OneDrive"
    / "Documents"
    / "Utviklingsprosjekter"
    / "galleriuthuset-2fe5c0104c73.json"
)
FOLDER_ID = "1jeRkZ9vFOAJs3CtJkdXM3J9hlwQtxudJ"

key_path = KEY if KEY.exists() else LEGACY_KEY
info = json.loads(key_path.read_text(encoding="utf-8"))
creds = service_account.Credentials.from_service_account_info(
    info,
    scopes=["https://www.googleapis.com/auth/drive.readonly"],
)
svc = build("drive", "v3", credentials=creds)

folder_query = f"'{FOLDER_ID}' in parents and trashed=false"
res = svc.files().list(q=folder_query, fields="files(id,name,mimeType)").execute()
print("In folder:")
for f in res.get("files", []):
    print(f"  {f['mimeType']}\t{f['name']}\t{f['id']}")

res2 = (
    svc.files()
    .list(
        q="mimeType='application/vnd.google-apps.spreadsheet'",
        pageSize=20,
        fields="files(id,name)",
    )
    .execute()
)
print("\nSpreadsheets visible to service account:")
for f in res2.get("files", []):
    print(f"  {f['name']}\t{f['id']}")
