"""KI-Team: Der Bot ist Teamleiter und gibt jede Rolle der KI, die dafür eingerichtet ist.
Ohne Schlüssel (oder bei Ausfall/Limit) übernimmt Gemini – es bricht nie etwas ab.
Schlüssel nur als GitHub-Secret: GROQ_API_KEY (gratis), optional XAI_API_KEY + XAI_MODEL, OPENAI_API_KEY + OPENAI_MODEL (kosten Geld)."""
import json, os, re, sys, time, urllib.error, urllib.request

ANBIETER = {
    'groq': ('https://api.groq.com/openai/v1/chat/completions', 'GROQ_API_KEY', os.environ.get('GROQ_MODEL') or 'openai/gpt-oss-120b'),
    'grok': ('https://api.x.ai/v1/chat/completions', 'XAI_API_KEY', os.environ.get('XAI_MODEL') or 'grok-4.7'),
    'chatgpt': ('https://api.openai.com/v1/chat/completions', 'OPENAI_API_KEY', os.environ.get('OPENAI_MODEL') or ''),
}
ROLLEN = {'jury': ['chatgpt', 'groq'], 'hook': ['grok', 'groq'], 'faktencheck': ['chatgpt', 'groq']}
_aus = set()


def besetzung(rolle):
    return [a for a in ROLLEN[rolle] if a not in _aus and os.environ.get(ANBIETER[a][1]) and ANBIETER[a][2]]


def frage(rolle, prompt, temperature=0.4):
    """JSON-Antwort der zuständigen KI oder None (dann macht es Gemini)."""
    for a in besetzung(rolle):
        url, key, model = ANBIETER[a]
        body = {'model': model, 'messages': [{'role': 'user', 'content': prompt}], 'response_format': {'type': 'json_object'}}
        if a != 'chatgpt':
            body['temperature'] = temperature
        for versuch in range(2):
            req = urllib.request.Request(url, json.dumps(body).encode(), {
                'Content-Type': 'application/json', 'Authorization': 'Bearer ' + os.environ[key], 'User-Agent': 'social-autopilot'})
            try:
                txt = json.load(urllib.request.urlopen(req, timeout=90))['choices'][0]['message']['content']
                r = json.loads(re.sub(r'^```(?:json)?|```$', '', txt.strip()))
                if isinstance(r, dict):
                    print(f'  [Team] {rolle}: {a} ({model})', file=sys.stderr)
                    return r
            except urllib.error.HTTPError as e:
                if e.code == 429 and versuch == 0:
                    time.sleep(62); continue  # Minutenlimit
                print(f'  [Team] {a} fällt aus ({e.code})', file=sys.stderr)
                if e.code != 400:
                    _aus.add(a)
            except Exception as e:  # noqa: BLE001
                print(f'  [Team] {a}: {type(e).__name__}', file=sys.stderr)
            break
    return None
