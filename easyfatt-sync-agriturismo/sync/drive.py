"""Accesso in sola lettura a Google Drive con un account di servizio."""
import hashlib
import json
import os

from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]
API = "https://www.googleapis.com/drive/v3/files"
FIELDS = "id,name,size,md5Checksum,modifiedTime,headRevisionId"


class Drive:
    def __init__(self):
        info = json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"])
        creds = service_account.Credentials.from_service_account_info(info, scopes=SCOPES)
        self.session = AuthorizedSession(creds)
        self.email = info.get("client_email")

    def find_file(self, file_id=None, folder_id=None, name=None):
        """Metadati del file: per id, oppure cercandolo per nome nella cartella."""
        if file_id:
            r = self.session.get(
                f"{API}/{file_id}",
                params={"fields": FIELDS, "supportsAllDrives": "true"},
                timeout=30,
            )
            if r.status_code == 200:
                return r.json()
            if r.status_code != 404 or not (folder_id and name):
                r.raise_for_status()
        if folder_id and name:
            q = f"'{folder_id}' in parents and name = '{name}' and trashed = false"
            r = self.session.get(
                API,
                params={
                    "q": q,
                    "fields": f"files({FIELDS})",
                    "orderBy": "modifiedTime desc",
                    "supportsAllDrives": "true",
                    "includeItemsFromAllDrives": "true",
                },
                timeout=30,
            )
            r.raise_for_status()
            files = r.json().get("files", [])
            if files:
                return files[0]
        raise FileNotFoundError(
            f"Archivio non trovato su Drive. È condiviso con {self.email}?"
        )

    def download(self, file_id, dest):
        """Scarica il file e restituisce l'md5 calcolato sui byte ricevuti."""
        md5 = hashlib.md5()
        tmp = dest + ".part"
        with self.session.get(
            f"{API}/{file_id}",
            params={"alt": "media", "supportsAllDrives": "true"},
            stream=True,
            timeout=300,
        ) as r:
            r.raise_for_status()
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(chunk_size=1024 * 1024):
                    f.write(chunk)
                    md5.update(chunk)
        os.replace(tmp, dest)
        return md5.hexdigest()
