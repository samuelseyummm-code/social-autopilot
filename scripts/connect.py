"""Einmaliges Verbinden eines Kontos. Läuft auf deinem Mac, schreibt die Zugangsdaten in .env.

    python scripts/connect.py youtube     (braucht client_secret.json aus der Google Cloud Console)
    python scripts/connect.py tiktok
    python scripts/connect.py instagram

Danach:  gh secret set -f .env   (lädt alles als GitHub-Secrets hoch)
Die Werte werden NICHT angezeigt – sie landen nur in der Datei .env (steht in .gitignore).
"""
from __future__ import annotations

import getpass
import secrets
import sys
import urllib.parse
import webbrowser
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"


def save_env(values: dict) -> None:
    current = {}
    if ENV.exists():
        for line in ENV.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                current[k] = v
    current.update({k: str(v) for k, v in values.items()})
    ENV.write_text("".join(f"{k}={v}\n" for k, v in current.items()))
    ENV.chmod(0o600)
    print(f"✅ Gespeichert in .env: {', '.join(values)}")


def ask_code(auth_url: str, state: str) -> str:
    print("\nIm Browser öffnet sich die Anmeldung. Danach landest du auf deiner Redirect-Seite.")
    print("Kopiere die KOMPLETTE Adresse aus der Adresszeile und füge sie hier ein.\n")
    webbrowser.open(auth_url)
    redirected = input("Adresse nach der Anmeldung: ").strip()
    q = urllib.parse.parse_qs(urllib.parse.urlparse(redirected).query)
    if q.get("state", [state])[0] != state:
        sys.exit("State passt nicht – bitte neu starten.")
    if "code" not in q:
        sys.exit(f"Kein Code in der Adresse gefunden: {q}")
    return q["code"][0].split("#")[0]


def youtube() -> None:
    from google_auth_oauthlib.flow import InstalledAppFlow

    secret_file = ROOT / "client_secret.json"
    if not secret_file.exists():
        sys.exit("client_secret.json fehlt (Google Cloud Console → Anmeldedaten → OAuth-Client 'Desktop' → JSON herunterladen).")
    flow = InstalledAppFlow.from_client_secrets_file(str(secret_file), [
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube.readonly",
    ])
    creds = flow.run_local_server(host="127.0.0.1", port=0, open_browser=True, access_type="offline", prompt="consent")
    save_env({"YT_CLIENT_ID": creds.client_id, "YT_CLIENT_SECRET": creds.client_secret,
              "YT_REFRESH_TOKEN": creds.refresh_token})


def drive() -> None:
    """Eigener Google-Zugang nur für die Video-Ablage (Google erlaubt YouTube+Drive nicht zusammen)."""
    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(str(ROOT / "client_secret.json"),
                                                     ["https://www.googleapis.com/auth/drive.file"])
    creds = flow.run_local_server(host="127.0.0.1", port=8799, open_browser=True, access_type="offline",
                                  prompt="consent", login_hint="samuelseyummm@gmail.com")
    save_env({"GDRIVE_REFRESH_TOKEN": creds.refresh_token})


def tiktok() -> None:
    key = input("TikTok Client Key: ").strip()
    secret = getpass.getpass("TikTok Client Secret (wird nicht angezeigt): ").strip()
    if "•" in key + secret or not key.isascii() or not secret.isascii():
        sys.exit("Da wurden nur Punkte (•••) kopiert. Erst auf den Pfeil neben dem Feld klicken, "
                 "damit der echte Wert erscheint, dann kopieren.")
    default = "https://samuelseyummm-code.github.io/autopilot-legal/callback.html"
    redirect = input(f"Redirect-URI [Enter = {default}]: ").strip() or default
    state = secrets.token_urlsafe(16)
    url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
        "client_key": key, "response_type": "code", "redirect_uri": redirect, "state": state,
        "scope": "user.info.basic,user.info.stats,video.publish,video.upload,video.list",
    })
    code = ask_code(url, state)
    r = requests.post("https://open.tiktokapis.com/v2/oauth/token/", data={
        "client_key": key, "client_secret": secret, "code": code,
        "grant_type": "authorization_code", "redirect_uri": redirect,
    }, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=30)
    data = r.json()
    if "refresh_token" not in data:
        sys.exit(f"Fehler: {data.get('error_description') or data}")
    save_env({"TT_CLIENT_KEY": key, "TT_CLIENT_SECRET": secret, "TT_REFRESH_TOKEN": data["refresh_token"]})


def instagram() -> None:
    app_id = input("Instagram App-ID (Meta-App → Instagram → API-Setup mit Instagram-Login): ").strip()
    secret = getpass.getpass("Instagram App-Geheimcode (wird nicht angezeigt): ").strip()
    redirect = input("Redirect-URI (genau wie in der Meta-App eingetragen): ").strip()
    state = secrets.token_urlsafe(16)
    url = "https://www.instagram.com/oauth/authorize?" + urllib.parse.urlencode({
        "client_id": app_id, "redirect_uri": redirect, "response_type": "code", "state": state,
        "scope": "instagram_business_basic,instagram_business_content_publish,instagram_business_manage_insights",
    })
    code = ask_code(url, state)
    short = requests.post("https://api.instagram.com/oauth/access_token", data={
        "client_id": app_id, "client_secret": secret, "grant_type": "authorization_code",
        "redirect_uri": redirect, "code": code,
    }, timeout=30).json()
    if "access_token" not in short:
        sys.exit(f"Fehler: {short}")
    long = requests.get("https://graph.instagram.com/access_token", params={
        "grant_type": "ig_exchange_token", "client_secret": secret, "access_token": short["access_token"],
    }, timeout=30).json()
    if "access_token" not in long:
        sys.exit(f"Fehler beim Langzeit-Token: {long}")
    me = requests.get("https://graph.instagram.com/me", params={
        "fields": "user_id,username", "access_token": long["access_token"]}, timeout=30).json()
    print(f"Verbunden mit @{me.get('username')}")
    save_env({"IG_USER_ID": me["user_id"], "IG_ACCESS_TOKEN": long["access_token"]})


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else ""
    {"youtube": youtube, "drive": drive, "tiktok": tiktok, "instagram": instagram}.get(
        which, lambda: sys.exit(__doc__))()
