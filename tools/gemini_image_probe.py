"""Prüft, welche Gemini-Bildmodelle mit dem Schlüssel gehen und ob es ein Gratis-Kontingent gibt."""
import base64, json, os, sys, urllib.request, urllib.error
KEY = os.environ['GEMINI_API_KEY']
BASE = 'https://generativelanguage.googleapis.com/v1beta'
def req(url, body=None):
    r = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                               headers={'Content-Type': 'application/json', 'x-goog-api-key': KEY})
    try:
        with urllib.request.urlopen(r, timeout=120) as f:
            return f.status, json.load(f)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:1500]
st, models = req(f'{BASE}/models?pageSize=200')
names = [m['name'] for m in models.get('models', [])] if st == 200 else []
img = [n for n in names if 'image' in n]
print('Bildmodelle:', img)
os.makedirs('probe', exist_ok=True)
prompt = ('Vertical 9:16 illustration: flat 2D cartoon character with thick outlines and big round eyes, '
          'young man in a yellow raincoat, standing in a 3D rendered rainy street at night, brick houses, warm lit windows, '
          'shallow depth of field, cinematic blue light, rain. No text.')
for n in img:
    st, res = req(f'{BASE}/{n}:generateContent', {'contents': [{'parts': [{'text': prompt}]}],
                  'generationConfig': {'responseModalities': ['IMAGE'], 'imageConfig': {'aspectRatio': '9:16'}}})
    if st == 200:
        parts = res['candidates'][0]['content']['parts']
        data = next((p['inlineData']['data'] for p in parts if 'inlineData' in p), None)
        if data:
            fn = 'probe/' + n.split('/')[-1] + '.png'; open(fn, 'wb').write(base64.b64decode(data))
            print('OK', n, res.get('usageMetadata'))
        else:
            print('KEIN BILD', n, json.dumps(res)[:400])
    else:
        print('FEHLER', st, n, str(res)[:900])
