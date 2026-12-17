"""Notfall-Anruf über CallMeBot (Telegram-Sprachanruf, kostenlos).

Variablen: ANRUF_TELEGRAM (@Benutzername, Pflicht), ANRUF_NAME (Name des Anrufers),
           ANRUF_STIMME (CallMeBot-Stimme, z. B. de-DE-Standard-B)
Einmalig: im Telegram-Bot @CallMeBot_txtbot auf Start drücken.
"""
from __future__ import annotations

import os
import re
import sys

import requests

API = "https://api.callmebot.com/start.php"


def anrufen(meldung: str) -> bool:
    user = os.environ.get("ANRUF_TELEGRAM", "").strip()
    if not user:
        print("[anruf] ANRUF_TELEGRAM fehlt – kein Anruf")
        return False
    if not user.startswith("@"):
        user = "@" + user
    name = os.environ.get("ANRUF_NAME", "").strip() or "dein Autopilot"
    stimme = os.environ.get("ANRUF_STIMME", "").strip() or "de-DE-Standard-B"
    text = f"Hallo, hier ist {name}. Notfall beim Social Autopilot. {meldung}"
    r = None
    for lang in (stimme, None):  # zweiter Versuch ohne Stimmwahl
        params = {"user": user, "text": text, "rpt": 2}
        if lang:
            params["lang"] = lang
        try:
            r = requests.get(API, params=params, timeout=60)
        except requests.RequestException as e:
            print(f"[anruf] fehlgeschlagen: {type(e).__name__}")
            return False
        if r.status_code < 300:
            break
    if r is None or r.status_code >= 300:
        print(f"[anruf] CallMeBot-Fehler HTTP {r.status_code if r is not None else '?'}")
        return False
    antwort = re.sub(r"<[^>]+>", " ", r.text)
    antwort = re.sub(r"\s+", " ", antwort).strip()
    print("[anruf] Antwort:", antwort[-300:])
    if re.search(r"ERROR|not authorized|not received", antwort, re.I) or "Starting Telegram" not in antwort:
        print("[anruf] CallMeBot hat den Anruf NICHT gestartet")
        return False
    print("[anruf] Anruf gestartet")
    return True


if __name__ == "__main__":
    if not anrufen(sys.argv[1] if len(sys.argv) > 1 else "Das ist ein Testanruf."):
        sys.exit(1)
