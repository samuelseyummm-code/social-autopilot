"""Lässt Gemini ein öffentliches YouTube-Video ansehen und beschreiben (Bild, Schnitt, Ton, Aufbau)."""
import base64, json, os, sys, time, urllib.request, urllib.error

url, frage = sys.argv[1], sys.argv[2]
key = os.environ['GEMINI_API_KEY']
last = None
for model in ('gemini-2.5-flash', 'gemini-2.5-pro', 'gemini-flash-latest'):
    body = {'contents': [{'parts': [{'fileData': {'fileUri': url}}, {'text': frage}]}],
            'generationConfig': {'temperature': 0.3}}
    req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                                 json.dumps(body).encode(), {'Content-Type': 'application/json', 'x-goog-api-key': key})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=600))
        print(f'=== Modell: {model} ===')
        print(r['candidates'][0]['content']['parts'][0]['text'])
        sys.exit(0)
    except urllib.error.HTTPError as e:
        last = f'{model}: {e.code} {e.read().decode()[:400]}'
        print('Fehler', last, file=sys.stderr)
        time.sleep(3)
sys.exit(f'Alle Modelle fehlgeschlagen: {last}')
