"""Musik-Tresor: lizenzierte Songs liegen nur verschlüsselt im (öffentlichen) Repo.

Die Pixabay-Lizenz erlaubt keine offene Weitergabe der Dateien. Darum:
  generator/music/tresor/zertifikat.pem   öffentlicher Teil, damit kann man nur VERschlüsseln
  generator/music/tresor/<bereich>__<datei>.enc   verschlüsselter Song
  Google Drive "Social Autopilot/Musik/musik_schluessel.pem"   geheimer Teil, nur der Bot kommt daran

  python src/musik_tresor.py einrichten   einmalig: Schlüsselpaar anlegen
  python src/musik_tresor.py laden        vor dem Rendern: Songs nach generator/music/<bereich>/ entschlüsseln

Neuer Song:
  openssl cms -encrypt -aes256 -binary -outform DER -in song.mp3 \
    -out generator/music/tresor/gym__song.mp3.enc generator/music/tresor/zertifikat.pem
  danach in tracks.json und LIZENZEN.md eintragen.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from googleapiclient.http import MediaFileUpload

import drive
from common import ROOT

MUSIK = ROOT / "generator" / "music"
TRESOR = MUSIK / "tresor"
ZERT = TRESOR / "zertifikat.pem"
NAME = "musik_schluessel.pem"


def _schluessel_id() -> str | None:
    q = f"name = '{NAME}' and '{drive.folder('Musik')}' in parents and trashed = false"
    f = drive._client().files().list(q=q, fields="files(id)").execute().get("files", [])
    return f[0]["id"] if f else None


def einrichten() -> None:
    if ZERT.exists() and _schluessel_id():
        print("[tresor] schon eingerichtet")
        return
    if _schluessel_id():
        sys.exit("[tresor] Schlüssel liegt in Drive, aber zertifikat.pem fehlt – nichts überschrieben")
    TRESOR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        key = Path(tmp) / NAME
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:3072", "-nodes", "-days", "36500",
                        "-subj", "/CN=social-autopilot-musik", "-keyout", str(key), "-out", str(ZERT)],
                       check=True, capture_output=True)
        drive._client().files().create(
            body={"name": NAME, "parents": [drive.folder("Musik")]},
            media_body=MediaFileUpload(str(key), mimetype="application/x-pem-file"), fields="id").execute()
    print("[tresor] eingerichtet: Schlüssel in Drive, Zertifikat im Repo")


def laden() -> int:
    songs = sorted(TRESOR.glob("*__*.enc"))
    if not songs:
        return 0
    n = 0
    with tempfile.TemporaryDirectory() as tmp:
        key = Path(tmp) / NAME
        fid = _schluessel_id()
        if not fid:
            raise RuntimeError("Schlüssel nicht in Drive gefunden")
        drive.download(fid, key)
        os.chmod(key, 0o600)
        for enc in songs:
            niche, datei = enc.name[:-4].split("__", 1)
            ziel = MUSIK / niche / datei
            ziel.parent.mkdir(exist_ok=True)
            subprocess.run(["openssl", "cms", "-decrypt", "-binary", "-inform", "DER", "-in", str(enc),
                            "-recip", str(ZERT), "-inkey", str(key), "-out", str(ziel)],
                           check=True, capture_output=True)
            n += 1
            print(f"[tresor] {niche}/{datei} geladen ({ziel.stat().st_size // 1024} KB)", flush=True)
    return n


if __name__ == "__main__":
    if sys.argv[1:] == ["einrichten"]:
        einrichten()
    elif sys.argv[1:] == ["laden"]:
        laden()
    else:
        sys.exit(__doc__)
