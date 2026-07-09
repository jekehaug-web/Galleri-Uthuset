import json
from pathlib import Path

from google.oauth2 import service_account
from googleapiclient.discovery import build

KEY = Path(__file__).resolve().parents[2] / "galleriuthuset-2fe5c0104c73.json"
FOLDER_ID = "1jeRkZ9vFOAJs3CtJkdXM3J9hlwQtxudJ"

info = json.loads(KEY.read_text(encoding="utf-8"))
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
