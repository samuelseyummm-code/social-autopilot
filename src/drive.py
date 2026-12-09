"""Google Drive als Video-Ablage, damit das GitHub-Repo klein bleibt.

Ordner:  Social Autopilot/Geplant/<Nische>/              noch nicht gepostet
         Social Autopilot/Gepostet/<JJJJ-MM>/<Nische>/   fertig gepostet
Nutzt denselben Google-Zugang wie YouTube (Scope drive.file: nur eigene Dateien der App).
"""
from __future__ import annotations

import json
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload

import os

from common import ROOT, env

ROOT_NAME = "Social Autopilot"
FOLDER = "application/vnd.google-apps.folder"
CACHE = ROOT / "data" / "drive_folders.json"
_svc = None


def enabled() -> bool:
    return bool(os.environ.get("GDRIVE_REFRESH_TOKEN")) and _check()


def _client():
    global _svc
    if _svc is None:
        creds = Credentials(None, refresh_token=env("GDRIVE_REFRESH_TOKEN"),
                            token_uri="https://oauth2.googleapis.com/token",
                            client_id=env("YT_CLIENT_ID"), client_secret=env("YT_CLIENT_SECRET"),
                            scopes=["https://www.googleapis.com/auth/drive.file"])
        _svc = build("drive", "v3", credentials=creds, cache_discovery=False)
    return _svc


_ok = None


def _check() -> bool:
    """Hat der Google-Zugang schon die Drive-Berechtigung?"""
    global _ok
    if _ok is None:
        try:
            _client().files().list(pageSize=1, fields="files(id)").execute()
            _ok = True
        except Exception as e:  # noqa: BLE001
            print(f"[drive] nicht verfügbar: {str(e)[:150]}")
            _ok = False
    return _ok


def folder(path: str) -> str:
    """Ordner-ID zu 'A/B/C' unter 'Social Autopilot' (legt fehlende an)."""
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    full = f"{ROOT_NAME}/{path}".strip("/")
    if full in cache:
        return cache[full]
    parent = None
    walked = []
    for name in full.split("/"):
        walked.append(name)
        key = "/".join(walked)
        if key in cache:
            parent = cache[key]
            continue
        q = f"name = '{name}' and mimeType = '{FOLDER}' and trashed = false"
        q += f" and '{parent}' in parents" if parent else " and 'root' in parents"
        found = _client().files().list(q=q, fields="files(id)").execute().get("files", [])
        if found:
            parent = found[0]["id"]
        else:
            meta = {"name": name, "mimeType": FOLDER, **({"parents": [parent]} if parent else {})}
            parent = _client().files().create(body=meta, fields="id").execute()["id"]
        cache[key] = parent
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(cache, indent=1, ensure_ascii=False))
    return parent


def upload(local: Path, path: str, name: str) -> dict:
    meta = {"name": name, "parents": [folder(path)]}
    media = MediaFileUpload(str(local), mimetype="video/mp4", resumable=True)
    return _client().files().create(body=meta, media_body=media, fields="id,webViewLink").execute()


def download(file_id: str, dest: Path) -> Path:
    req = _client().files().get_media(fileId=file_id)
    with open(dest, "wb") as fh:
        dl = MediaIoBaseDownload(fh, req, chunksize=8 * 1024 * 1024)
        done = False
        while not done:
            _, done = dl.next_chunk()
    return dest


def move(file_id: str, path: str) -> None:
    f = _client().files().get(fileId=file_id, fields="parents").execute()
    _client().files().update(fileId=file_id, addParents=folder(path),
                             removeParents=",".join(f.get("parents", [])), fields="id").execute()


INDEX = ROOT / "data" / "drive_index.json"


def index() -> dict:
    return json.loads(INDEX.read_text()) if INDEX.exists() else {}


def save_index(data: dict) -> None:
    INDEX.parent.mkdir(exist_ok=True)
    INDEX.write_text(json.dumps(data, indent=1, ensure_ascii=False))


def archive(item: dict, month: str) -> bool:
    """Gepostetes Video nach 'Gepostet/<Monat>/<Nische>' und aus dem Repo löschen."""
    idx = index()
    rec = idx.get(item["id"], {})
    if rec.get("status") == "gepostet":
        return False
    target = f"Gepostet/{month}/{item.get('niche') or 'sonstige'}"
    local = ROOT / item["video"] if item.get("video") else None
    fid = rec.get("id") or item.get("drive_id")
    if fid:
        move(fid, target)
    elif local and local.is_file():
        res = upload(local, target, f"{item['id']}.mp4")
        fid, rec["url"] = res["id"], res.get("webViewLink")
    else:
        return False
    rec.update(id=fid, status="gepostet", folder=target)
    idx[item["id"]] = rec
    save_index(idx)
    if local and local.is_file():
        local.unlink()
    print(f"[drive] {item['id']} -> {target}")
    return True
