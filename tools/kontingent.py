"""Zeigt je Modell, ob das Gemini-Kontingent frei ist (1 Mini-Anfrage pro Modell)."""
import json, os, re, sys, urllib.request, urllib.error
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'generator'))
import make_video as m
for model in [m.TEXT_MODEL] + m.TEXT_FALLBACKS:
    req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                                 json.dumps({'contents': [{'parts': [{'text': 'Sag ok'}]}]}).encode(),
                                 {'Content-Type': 'application/json', 'x-goog-api-key': m.api_key()})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=60))
        print('KONTINGENT', model, 'frei', r.get('modelVersion'))
    except urllib.error.HTTPError as e:
        t = e.read().decode()
        print('KONTINGENT', model, e.code, re.findall(r'"(?:quotaId|quotaValue|retryDelay)": *"([^"]+)"', t) or t[:300].replace(chr(10), ' '))
    except Exception as e:
        print('KONTINGENT', model, type(e).__name__)
