"""Notfall-Anruf über Twilio. Ohne die Twilio-Secrets passiert nichts.

Secrets:   TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM, ANRUF_AN
Variablen: ANRUF_NAME (Name des Anrufers), ANRUF_STIMME (Twilio-Stimme),
           ANRUF_AUDIO_URL (eigene Aufnahme als MP3, läuft vor der Meldung)
"""
from __future__ import annotations

import os
import re
import sys
from xml.sax.saxutils import escape, quoteattr

import requests


def anrufen(meldung: str) -> bool:
    keys = ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM", "ANRUF_AN")
    werte = [os.environ.get(k, "").strip() for k in keys]
    if not all(werte):
        print("[anruf] Twilio-Secrets fehlen – kein Anruf")
        return False
    sid, token, von, an = werte
    name = os.environ.get("ANRUF_NAME", "").strip() or "dein Autopilot"
    stimme = os.environ.get("ANRUF_STIMME", "").strip() or "Polly.Vicki-Neural"
    audio = os.environ.get("ANRUF_AUDIO_URL", "").strip()
    text = f"Hallo, hier ist {name}. Notfall beim Social Autopilot. {meldung}"
    say = f'<Say language="de-DE" voice={quoteattr(stimme)}>{escape(text)}</Say>'
    play = f"<Play>{escape(audio)}</Play>" if audio else ""
    twiml = f'<Response>{play}<Pause length="1"/>{say}<Pause length="1"/>{say}</Response>'
    api = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json"
    try:
        r = requests.post(api, auth=(sid, token), data={"To": an, "From": von, "Twiml": twiml}, timeout=30)
        if r.status_code == 400:  # Testkonto: eigener Text nicht erlaubt -> feste Twilio-Ansage, Handy klingelt trotzdem
            print("[anruf] Eigener Text abgelehnt – versuche feste Ansage ohne Sprechtext")
            r = requests.post(api, auth=(sid, token), timeout=30, data={
                "To": an, "From": von, "Url": "http://demo.twilio.com/docs/voice.xml"})
    except requests.RequestException as e:
        print(f"[anruf] fehlgeschlagen: {type(e).__name__}")
        return False
    if r.status_code >= 300:  # Antwort nicht komplett ausgeben: sie kann Nummern enthalten
        try:
            d = r.json()
            grund = f"{d.get('code')}: {re.sub(r'[0-9]{5,}', '***', str(d.get('message')))}"
        except ValueError:
            grund = "ohne Angabe"
        print(f"[anruf] Twilio-Fehler HTTP {r.status_code} – {grund}")
        return False
    print("[anruf] Anruf gestartet")
    return True


if __name__ == "__main__":
    if not anrufen(sys.argv[1] if len(sys.argv) > 1 else "Das ist ein Testanruf."):
        sys.exit(1)
