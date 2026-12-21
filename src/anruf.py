"""Notfall-Anruf über CallMeBot (Telegram-Sprachanruf, kostenlos).

Variablen: ANRUF_TELEGRAM (@Benutzername, Pflicht), ANRUF_NAME (Name des Anrufers),
           ANRUF_STIMME (CallMeBot-Stimme, z. B. de-DE-Standard-B)
Einmalig: im Telegram-Bot @CallMeBot_txtbot auf Start drücken.
"""
from __future__ import annotations

import os
import re
import sys
import time

import requests

API = "https://api.callmebot.com/start.php"


def _versuch(user: str, text: str, stimme: str) -> tuple[bool, str]:
    r = None
    for lang in (stimme, None):  # zweiter Versuch ohne Stimmwahl
        params = {"user": user, "text": text, "rpt": 2}
        if lang:
            params["lang"] = lang
        try:
            r = requests.get(API, params=params, timeout=90)
        except requests.RequestException as e:
            return False, type(e).__name__
        if r.status_code < 300:
            break
    if r is None or r.status_code >= 300:
        return False, f"HTTP {r.status_code if r is not None else '?'}"
    antwort = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.text)).strip()
    if re.search(r"ERROR|not authorized|not received|FLOOD|skipped", antwort, re.I) or "Starting Telegram" not in antwort:
        return False, antwort[-200:]
    return True, antwort[-120:]


def anrufen(meldung: str, versuche: int = 5) -> bool:
    user = os.environ.get("ANRUF_TELEGRAM", "").strip()
    if not user:
        print("[anruf] ANRUF_TELEGRAM fehlt – kein Anruf")
        return False
    if not user.startswith("@"):
        user = "@" + user
    name = os.environ.get("ANRUF_NAME", "").strip() or "dein Autopilot"
    stimme = os.environ.get("ANRUF_STIMME", "").strip() or "de-DE-Standard-B"
    text = f"Hallo, hier ist {name}. Notfall beim Social Autopilot. {meldung}"
    for n in range(1, versuche + 1):
        ok, info = _versuch(user, text, stimme)
        print(f"[anruf] Versuch {n}/{versuche}: {'OK' if ok else 'fehlgeschlagen'} – {info}")
        if ok:
            print("[anruf] Anruf gestartet")
            return True
        if "not authorized" in info.lower():
            break  # Wiederholen hilft nicht
        if n < versuche:
            time.sleep(70)  # CallMeBot sperrt Wiederholungen unter 65 s
    print("[anruf] CallMeBot hat den Anruf NICHT gestartet")
    return False


if __name__ == "__main__":
    if not anrufen(sys.argv[1] if len(sys.argv) > 1 else "Das ist ein Testanruf."):
        sys.exit(1)
