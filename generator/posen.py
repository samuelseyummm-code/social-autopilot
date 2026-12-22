"""Posen-Sammlung: fehlt eine Handlung, entwirft Gemini sie als Zahlen (Handpositionen, Beine, Gegenstand),
der Bot zeichnet Testbilder, eine Kontrolle beurteilt sie, gute Posen landen in data/posen.json."""
import json, os, re, subprocess, sys, tempfile, time, unicodedata

DIR = os.path.dirname(os.path.abspath(__file__))
FILE = os.environ.get('POSEN_FILE') or os.path.join(os.path.dirname(DIR), 'data', 'posen.json')
MAX_NEU = int(os.environ.get('POSEN_MAX_NEU', '4'))          # neue Posen pro Video
BUDGET = int(os.environ.get('POSEN_BUDGET_S', '600'))        # Sekunden pro Video
MIN_PUNKTE = 7
BEINE = ('stehen', 'gehen', 'sitzen', 'knien', 'haengen')
GERAETE = ('barren', 'stange', 'hantelstange', 'tisch')
DINGE = ('kurzhantel', 'pfanne', 'tuch', 'papier', 'klebezettel', 'zettelblock', 'pullover', 'waesche', 'flasche', 'glas', 'topf', 'ladekabel')  # gezeichnet in story.html (DING)
ERSATZ = {'kurzhantel': '🏋️', 'pfanne': '🍳', 'tuch': '🧻', 'papier': '📄', 'klebezettel': '📝', 'zettelblock': '📝', 'pullover': '👕', 'waesche': '🧺', 'flasche': '🍼', 'glas': '🥛', 'topf': '🍲', 'ladekabel': '🔌'}
WO = ('rechts', 'links', 'beide', 'tisch', 'boden')

SCHEMA = """KOORDINATEN: x 0 = Körpermitte, + = rechts im Bild, - = links. y 0 = Boden, 37 = Hüfte, 50 = Bauch, 66 = Schulter, 85 = Gesicht, 100 = Haare.
Die Schultern sitzen bei x = 15 und x = -15; jede Hand kommt höchstens 37 Einheiten von ihrer Schulter weg. Man sieht die Figur von VORNE.
FELDER:
 "hand_r": [x, y]  rechte Hand im Bild (meist x > 0)      "hand_l": [x, y]  linke Hand (meist x < 0)
 "hand_r2" / "hand_l2": [x, y]  zweite Position – die Hand bewegt sich hin und her (nur wenn sie sich bewegt)
 "ellbogen": "aussen" oder "unten"
 "fest": true  wenn die Hände an einem Gerät bleiben und sich der KÖRPER bewegt (Dips, Klimmzug, Liegestütz-artig)
 "tief" / "tief2": 0 = aufrecht, 16 = tiefe Hocke; minus = Körper höher (nur bei "haengen")
 "neigung" / "neigung2": Oberkörper seitlich geneigt in Grad, -40 bis 40
 "beine": "stehen" | "gehen" | "sitzen" | "knien" | "haengen" (Füße in der Luft)
 "geraet": null | "barren" (Dips) | "stange" (Klimmzug) | "hantelstange" (in beiden Händen) | "tisch" (Tischplatte bei y 37, Hände darauf bei y 41)
 "dinge": höchstens 2 Gegenstände [{"emoji": "<1 gängiges Emoji ODER ein Name aus: kurzhantel, pfanne (leer), tuch (auch Küchenpapier/Lappen), papier, klebezettel, zettelblock, pullover, waesche (gefalteter Stapel), flasche (Wasser), glas, topf, ladekabel>", "wo": "rechts" | "links" (in dieser Hand) | "beide" (zwischen den Händen) | "tisch" | "boden", "groesse": 0.6 bis 2.2, "dreh": Grad, "x": nur bei tisch/boden}]
 "tempo": Bewegungen pro Sekunde, 0 = still, normal 0.4 bis 1.2"""


def load():
    try:
        return json.load(open(FILE, encoding='utf8'))
    except (OSError, ValueError):
        return {'info': '', 'posen': {}}


def names():
    return list(load()['posen'])


def specs():
    return {k: v['c'] for k, v in load()['posen'].items()}


def nur_gym(c):
    return bool(c) and (c.get('geraet') in ('barren', 'stange', 'hantelstange') or any(d['emoji'] in ('kurzhantel', '🏋️') for d in c.get('dinge', [])))


def liste():
    return '; '.join(f"{k} = {v['text']}" for k, v in load()['posen'].items())


def is_new(pose):
    return isinstance(pose, str) and pose.lower().startswith('neu:') and len(pose.strip()) > 7


def ist_emoji(e):
    return isinstance(e, str) and 0 < len(e) <= 8 and all(ord(x) >= 0x2190 and not 0x2E80 <= ord(x) <= 0xFAFF or x in '\u200d\ufe0f' for x in e)


def _num(v, lo, hi, default=None):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    return default if f != f else round(max(lo, min(hi, f)), 2)


def _hand(v, side):
    if not isinstance(v, (list, tuple)) or len(v) != 2:
        return None
    x, y = _num(v[0], -52, 52), _num(v[1], 5, 118)
    if x is None or y is None:
        return None
    if x * side < -14:  # Arm darf den Körper nur leicht überkreuzen
        x = -14 * side
    return [x, y]


def clean(raw):
    """Feste Grenzen: nur bekannte Felder und Werte, nichts Verdrehtes. None = unbrauchbar."""
    if not isinstance(raw, dict):
        return None
    c = {'hand_r': _hand(raw.get('hand_r'), 1), 'hand_l': _hand(raw.get('hand_l'), -1)}
    if not c['hand_r'] or not c['hand_l']:
        return None
    for k, side in (('hand_r2', 1), ('hand_l2', -1)):
        h = _hand(raw.get(k), side)
        if h:
            c[k] = h
    c['beine'] = raw.get('beine') if raw.get('beine') in BEINE else 'stehen'
    lo, hi = {'haengen': (-22, 15), 'knien': (0, 0), 'sitzen': (0, 0), 'gehen': (0, 4)}.get(c['beine'], (0, 17))
    for k in ('tief', 'tief2'):
        n = _num(raw.get(k), lo, hi)
        if n is not None:
            c[k] = n
    for k in ('neigung', 'neigung2'):
        n = _num(raw.get(k), -40, 40)
        if n is not None:
            c[k] = n
    if raw.get('ellbogen') == 'unten':
        c['ellbogen'] = 'unten'
    if raw.get('fest') is True:
        c['fest'] = True
    if raw.get('geraet') in GERAETE:
        c['geraet'] = raw['geraet']
    dinge = []
    for d in raw.get('dinge') or []:
        if not isinstance(d, dict) or d.get('wo') not in WO:
            continue
        e = d.get('emoji')
        if e not in DINGE and not ist_emoji(e):
            continue
        if d['wo'] == 'tisch' and c.get('geraet') != 'tisch':
            continue
        x = {'emoji': e, 'wo': d['wo'], 'groesse': _num(d.get('groesse'), .6, 2.2, 1)}
        if _num(d.get('dreh'), -180, 180):
            x['dreh'] = _num(d['dreh'], -180, 180)
        if _num(d.get('x'), -35, 35) is not None:
            x['x'] = _num(d['x'], -35, 35)
        dinge.append(x)
    if dinge:
        c['dinge'] = dinge[:2]
    c['tempo'] = _num(raw.get('tempo'), 0, 1.6, 0)
    return c


def stills(c, loc, who):
    """Zwei Testbilder: beide Enden der Bewegung."""
    t2 = 1 / (2 * c['tempo']) if c.get('tempo') else .7
    vis = {'loc': loc, 'shot': 'wide', 'chars': [{'who': who, 'pose': 'test', 'expr': 'neutral'}], 'overlay': None}
    with tempfile.TemporaryDirectory() as d:
        job = os.path.join(d, 'a.json')
        json.dump({'poses': {'test': c}, 'shots': [{'t': 0, 'visual': vis}, {'t': t2, 'visual': vis}]}, open(job, 'w', encoding='utf8'))
        subprocess.run(['node', os.path.join(DIR, 'pose_still.mjs'), job, d], check=True, timeout=120)
        return [open(os.path.join(d, f'{i}.jpg'), 'rb').read() for i in (0, 1)]


def judge(ask, text, imgs):
    """Erst blind (was sieht man?), dann Vergleich mit der gewünschten Handlung – so winkt die Kontrolle nichts durch."""
    blind = ask('Zwei Bilder einer Comicfigur: Anfang und Ende derselben Bewegung. Beschreibe nur, was du wirklich siehst. '
                'Antworte NUR mit JSON: {"handlung":"<was tut die Figur gerade?>","fehler":"<verdrehte Arme, schwebende oder verdeckte Teile, sonst leer>"}',
                temperature=0.1, images=imgs)
    r = ask(f"""Gewünschte Handlung: "{text}".
Jemand, der den Wunsch NICHT kannte, beschrieb die Bilder so: {json.dumps(blind, ensure_ascii=False)}
Beurteile die 2 Bilder (Anfang und Ende der Bewegung) streng: Erkennt man die Handlung ohne Erklärung? Ist der Körper glaubwürdig (Arme, Beine, Gegenstand in der Hand, Gesicht frei)?
10 = sofort klar, 7 = gut erkennbar, 4 = nur mit Erklärung, 1 = falsch. Weicht die Beschreibung klar vom Wunsch ab, höchstens 5.
Antworte NUR mit JSON: {{"punkte": <1-10>, "problem": "<was genau in Zahlen/Feldern ändern?>"}}""", temperature=0.1, images=imgs)
    if not isinstance(r, dict):
        return 0, 'Antwort unlesbar'
    return _num(r.get('punkte'), 0, 10, 0), str(r.get('problem') or '')[:400]


def slug(text, taken):
    s = unicodedata.normalize('NFKD', text.lower().replace('ß', 'ss')).encode('ascii', 'ignore').decode()
    s = re.sub(r'[^a-z0-9]+', '_', s).strip('_')[:32].strip('_') or 'pose'
    base, n = s, 2
    while s in taken:
        s, n = f'{base}_{n}', n + 1
    return s


def design(ask, text, loc, who, builtin, deadline):
    """Gibt (name, None) bei Erfolg, sonst (None, emoji für das Ersatz-Symbol)."""
    lib, feedback, emoji, bilder = load(), '', None, None
    bsp = {k: v['c'] for k, v in list(lib['posen'].items())[:8]}
    for versuch in range(3):
        if time.time() > deadline:
            break
        try:
            raw = ask(f"""Du entwirfst eine Pose für eine Comicfigur. Handlung: "{text}". Ort: {loc}.
{SCHEMA}
BEISPIELE, die gut funktionieren: {json.dumps(bsp, ensure_ascii=False)}
Passt eine vorhandene Pose GENAU, antworte {{"vorhanden": "<name>"}}. Vorhanden: {liste()}
Zeige den typischsten Moment der Handlung, den man in 1 Sekunde erkennt. Der wichtigste Gegenstand gehört in die Hand oder auf den Tisch.
{f'DEIN LETZTER ENTWURF WAR ZU SCHWACH (die 2 Bilder zeigen ihn: Anfang und Ende der Bewegung). Schau dir die Bilder an und verbessere ihn deutlich: {feedback}' if feedback else ''}
Antworte NUR mit JSON: {{"hand_r":[x,y],"hand_l":[x,y], …}}""", temperature=0.4, images=bilder if feedback else None)
            if isinstance(raw, dict) and raw.get('vorhanden') in lib['posen']:
                print(f'  Pose „{text}“: vorhandene genommen ({raw["vorhanden"]})', file=sys.stderr)
                return raw['vorhanden'], None
            c = clean(raw)
            if not c:
                feedback = 'Format falsch: hand_r und hand_l müssen [x, y] mit Zahlen sein.'
                continue
            emoji = next((ERSATZ.get(d['emoji'], d['emoji']) for d in c.get('dinge', [])), emoji)
            bilder = stills(c, loc, who)
            pts, problem = judge(ask, text, bilder)
        except (Exception, SystemExit) as e:
            print(f'  Pose „{text}“: Versuch {versuch + 1} abgebrochen ({str(e)[:120]})', file=sys.stderr)
            continue
        print(f'  Pose „{text}“: Versuch {versuch + 1} → {pts:.0f}/10 {problem[:120]}', file=sys.stderr)
        if pts >= MIN_PUNKTE:
            name = slug(text, set(lib['posen']) | set(builtin))
            lib['posen'][name] = {'text': text[:80], 'c': c, 'punkte': pts, 'neu': time.strftime('%Y-%m-%d')}
            json.dump(lib, open(FILE, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
            return name, None
        print(f'    Entwurf: {json.dumps(c, ensure_ascii=False)}', file=sys.stderr)
        ALLE.append((text, pts, c, bilder))
        feedback = f'{json.dumps(c, ensure_ascii=False)} – {pts:.0f}/10: {problem}'
    return None, emoji


ALLE = []  # verworfene Entwürfe (nur für Tests)


class Werkstatt:
    """Merkt sich pro Video, welche neuen Posen schon entworfen oder gescheitert sind."""
    def __init__(self, ask, builtin):
        self.ask, self.builtin, self.done, self.count, self.used = ask, builtin, {}, 0, 0.0

    def resolve(self, visual):
        for ch in visual.get('chars') or []:
            if not is_new(ch.get('pose')):
                continue
            text = re.sub(r'\s+', ' ', ch['pose'][4:]).strip()[:80]
            key = text.lower()
            if key not in self.done:
                if self.count >= MAX_NEU or self.used >= BUDGET:
                    self.done[key] = (None, None)
                else:
                    self.count += 1
                    t0 = time.time()
                    self.done[key] = design(self.ask, text, visual.get('loc', 'bedroom'), ch.get('who', 'du'), self.builtin, t0 + BUDGET - self.used)
                    self.used += time.time() - t0
            name, emoji = self.done[key]
            ch['pose'] = name or 'stand'
            if not name and emoji and not visual.get('overlay'):  # lieber den Gegenstand groß als eine falsche Pose
                visual['overlay'] = {'kind': 'item', 'emoji': emoji, 'text': ''}
        return visual
