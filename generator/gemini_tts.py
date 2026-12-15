"""German voiceover with Google Gemini TTS (free tier). Reads GEMINI_API_KEY from .env.

Usage:
  python3 gemini_tts.py skript.txt out.wav --voice Puck --style "Erzähl das spannend ..."
  python3 gemini_tts.py "Ein Satz." out.wav
Voices (examples): Puck (upbeat), Fenrir (excitable), Charon (informative), Orus (firm),
                   Sadachbia (lively), Kore (firm, f), Aoede (breezy, f), Leda (youthful, f)
"""
import argparse, base64, json, os, sys, time, urllib.request, urllib.error, wave

DIR = os.path.dirname(os.path.abspath(__file__))
# a short direction ending in ':' is treated as instruction, not read aloud
STYLE = 'Sag das locker, natürlich und zügig wie ein TikTok-Creator, der einem Freund einen Trick verrät'


def api_key():
    if os.environ.get('GEMINI_API_KEY'):
        return os.environ['GEMINI_API_KEY']
    if not os.path.exists(os.path.join(DIR, '.env')):
        sys.exit('GEMINI_API_KEY fehlt')
    for line in open(os.path.join(DIR, '.env'), encoding='utf8'):
        if line.startswith('GEMINI_API_KEY='):
            return line.split('=', 1)[1].strip().strip('"')
    sys.exit('GEMINI_API_KEY fehlt in .env')


class DailyQuota(Exception):
    """Free tier: ~10 TTS requests per day per model."""


# each model has its own free daily quota -> fall back to the next one
FALLBACK_MODELS = ['gemini-3.1-flash-tts-preview', 'gemini-2.5-flash-preview-tts', 'gemini-2.5-pro-preview-tts']


def tts_any(text, voice, style):
    for m in FALLBACK_MODELS:
        try:
            return tts(text, voice, style, m)
        except DailyQuota:
            print(f'  Tageslimit für {m} erreicht, nehme nächstes Modell', file=sys.stderr)
    raise DailyQuota('Alle TTS-Modelle haben ihr Tageslimit erreicht')


def tts(text, voice, style, model):
    body = {
        'contents': [{'parts': [{'text': f'{style}: {text}'}]}],
        'generationConfig': {'responseModalities': ['AUDIO'],
                             'speechConfig': {'voiceConfig': {'prebuiltVoiceConfig': {'voiceName': voice}}}},
    }
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
    for attempt in range(5):
        req = urllib.request.Request(url, json.dumps(body).encode(),
                                     {'Content-Type': 'application/json', 'x-goog-api-key': api_key()})
        try:
            r = json.load(urllib.request.urlopen(req, timeout=300))
            try:
                return base64.b64decode(r['candidates'][0]['content']['parts'][0]['inlineData']['data'])
            except (KeyError, IndexError, TypeError):  # Antwort ohne Audio (z.B. finishReason OTHER) -> erneut versuchen
                if attempt < 4:
                    print('  TTS ohne Audio, neuer Versuch', file=sys.stderr)
                    time.sleep(8); continue
                raise
        except urllib.error.HTTPError as e:
            full = e.read().decode()
            msg = full[:300]
            if e.code == 429 and 'PerDay' in full:
                raise DailyQuota(model)
            if e.code in (429, 500, 503) and attempt < 4:
                print(f'  {e.code}, neuer Versuch in {20 * (attempt + 1)}s', file=sys.stderr)
                time.sleep(20 * (attempt + 1)); continue
            sys.exit(f'Gemini-Fehler {e.code}: {msg}')
        except (TimeoutError, urllib.error.URLError, ConnectionError) as e:
            if attempt < 4:
                print(f'  {type(e).__name__}, neuer Versuch', file=sys.stderr)
                time.sleep(10); continue
            raise


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('text'); ap.add_argument('out')
    ap.add_argument('--voice', default='Puck'); ap.add_argument('--style', default=STYLE)
    ap.add_argument('--model', default='gemini-3.1-flash-tts-preview')
    a = ap.parse_args()
    text = open(a.text, encoding='utf8').read().strip() if os.path.isfile(a.text) else a.text
    pcm = tts(text, a.voice, a.style, a.model)
    with wave.open(a.out, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
    print(f'saved {a.out} ({len(pcm) / 48000:.1f}s)')


if __name__ == '__main__':
    main()
