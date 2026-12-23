"""Posen-Sammlung: fehlt eine Handlung, entwirft Gemini sie als Zahlen (Handpositionen, Beine, Gegenstand),
der Bot zeichnet Testbilder, eine Kontrolle beurteilt sie, gute Posen landen in data/posen.json."""
import json, os, re, subprocess, sys, tempfile, time, unicodedata

DIR = os.path.dirname(os.path.abspath(__file__))
FILE = os.environ.get('POSEN_FILE') or os.path.join(os.path.dirname(DIR), 'data', 'posen.json')
MAX_NEU = int(os.environ.get('POSEN_MAX_NEU', '2'))          # neue Posen pro Video
BUDGET = int(os.environ.get('POSEN_BUDGET_S', '600'))        # Sekunden pro Video
MIN_PUNKTE = 7
BEINE = ('stehen', 'gehen', 'sitzen', 'knien', 'haengen')
GERAETE = ('barren', 'stange', 'hantelstange', 'tisch', 'latzug')  # die KI-Entwürfe; 'spuele' und 'kleiderstange' nur in BEWEGUNG
DINGE = ('kurzhantel', 'pfanne', 'tuch', 'papier', 'klebezettel', 'zettelblock', 'pullover', 'waesche', 'flasche', 'glas', 'topf', 'ladekabel', 'brett', 'holzbrett', 'streichholz', 'handy', 'krawatte')  # gezeichnet in story.html (DING)
ERSATZ = {'kurzhantel': '🏋️', 'pfanne': '🍳', 'tuch': '🧻', 'papier': '📄', 'klebezettel': '📝', 'zettelblock': '📝', 'pullover': '👕', 'waesche': '🧺', 'flasche': '🍼', 'glas': '🥛', 'topf': '🍲', 'ladekabel': '🔌', 'brett': '🪵', 'holzbrett': '🪵', 'streichholz': '🔥', 'handy': '📱', 'krawatte': '👔'}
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
 "geraet": null | "barren" (Dips) | "stange" (Klimmzug) | "hantelstange" (in beiden Händen) | "latzug" (Stange am Kabel von oben, in beiden Händen) | "tisch" (Tischplatte bei y 37, Hände darauf bei y 41)
 "dinge": höchstens 2 Gegenstände [{"emoji": "<1 gängiges Emoji ODER ein Name aus: kurzhantel, pfanne (leer), tuch (auch Küchenpapier/Lappen), papier, klebezettel, zettelblock, pullover, waesche (gefalteter Stapel), flasche (Wasser), glas, topf, ladekabel>", "wo": "rechts" | "links" (in dieser Hand) | "beide" (zwischen den Händen) | "tisch" | "boden", "groesse": 0.6 bis 2.2, "dreh": Grad, "x": nur bei tisch/boden}]
 "tempo": Bewegungen pro Sekunde, 0 = still, normal 0.4 bis 1.2"""


# Geprüfte Bewegungen, in die jeder Gegenstand passt: "mach:<bewegung>:<ding>" oder "mach:<bewegung>:<ding>><ziel>".
# Die KI wählt nur Bewegung + Gegenstand; Arme und Körper stimmen dadurch immer.
def _t(d, g=1.2, **k):
    return {'emoji': d, 'groesse': g, **k}


L_TISCH = [-26, 41]
BEWEGUNG = {
    'zeigen': ('hält den Gegenstand hoch', lambda d, z: {'hand_r': [33, 69], 'hand_r2': [35, 73], 'hand_l': [-21, 34], 'dinge': [_t(d, 1.7, wo='rechts')], 'tempo': .5}),
    'ansehen': ('hält ihn mit beiden Händen vor sich', lambda d, z: {'hand_r': [15, 51], 'hand_l': [-15, 51], 'hand_r2': [15, 54], 'hand_l2': [-15, 54], 'ellbogen': 'unten', 'dinge': [_t(d, 1.6, wo='beide')], 'tempo': .4}),
    'riechen': ('riecht daran (Geruch sichtbar)', lambda d, z: {'hand_r': [13, 58], 'hand_l': [-13, 58], 'hand_r2': [13, 61], 'hand_l2': [-13, 61], 'ellbogen': 'unten', 'effekt': 'duft', 'dinge': [_t(d, 1.2, wo='beide')], 'tempo': .5}),
    'streuen': ('streut es auf das Ziel', lambda d, z: {'hand_r': [16, 65], 'hand_r2': [10, 65], 'hand_l': L_TISCH, 'geraet': 'tisch', 'effekt': 'korn', 'dinge': [_t(d, 1.2, wo='rechts', dreh=-155), _t(z or 'brett', 1.8, wo='tisch', x=6)], 'tempo': 1.6}),
    'giessen': ('gießt es in/auf das Ziel', lambda d, z: {'hand_r': [22, 63], 'hand_r2': [21, 65], 'hand_l': L_TISCH, 'geraet': 'tisch', 'effekt': 'strahl', 'dinge': [_t(d, 1.4, wo='rechts', dreh=-115), _t(z or 'glas', 1.3, wo='tisch', x=8, vorne=True)], 'tempo': .5}),
    'reiben': ('reibt damit über das Ziel', lambda d, z: {'hand_r': [-4, 45], 'hand_r2': [20, 45], 'hand_l': L_TISCH, 'neigung': -2, 'neigung2': 5, 'geraet': 'tisch', 'dinge': [_t(d, 1.0, wo='rechts'), _t(z or 'brett', 2, wo='tisch', x=8)], 'tempo': 1.1}),
    'schrubben': ('schrubbt kräftig mit Schaum', lambda d, z: {'hand_r': [-4, 45], 'hand_r2': [20, 45], 'hand_l': L_TISCH, 'neigung': -4, 'neigung2': 8, 'geraet': 'tisch', 'effekt': 'schaum', 'dinge': [_t(d, 1.0, wo='rechts'), _t(z or 'brett', 2, wo='tisch', x=8)], 'tempo': 1.6}),
    'abspuelen': ('spült es unter dem Wasserhahn ab', lambda d, z: {'hand_r': [13, 47], 'hand_l': [-13, 47], 'hand_r2': [15, 49], 'hand_l2': [-11, 49], 'geraet': 'spuele', 'dinge': [_t(d, 1.2, wo='beide')], 'tempo': .8}),
    'ruehren': ('rührt damit im Ziel', lambda d, z: {'hand_r': [14, 66], 'hand_r2': [4, 66], 'hand_l': L_TISCH, 'geraet': 'tisch', 'dinge': [_t(d, 1.3, wo='rechts', dreh=-135, haengt=True), _t(z or 'topf', 1.9, wo='tisch', x=8, vorne=True)], 'tempo': 1}),
    'schneiden': ('schneidet das Ziel, z. B. schneiden:🔪>🧅', lambda d, z: {'hand_r': [25, 63], 'hand_r2': [22, 54], 'hand_l': [-16, 43], 'geraet': 'tisch', 'dinge': [_t(d, 1.7, wo='rechts', dreh=90, dx=-.3, dy=.3), _t(z or 'brett', 1.6, wo='tisch', x=2)], 'tempo': 1.4}),
    'hinstellen': ('stellt es auf den Tisch', lambda d, z: {'hand_r': [22, 60], 'hand_r2': [16, 44], 'hand_l': L_TISCH, 'geraet': 'tisch', 'dinge': [_t(d, 1.5, wo='rechts')], 'tempo': .5}),
    'hineinlegen': ('legt es in das Ziel', lambda d, z: {'hand_r': [10, 66], 'hand_r2': [7, 52], 'hand_l': L_TISCH, 'geraet': 'tisch', 'dinge': [_t(d, 1.1, wo='rechts', haengt=True), _t(z or '📦', 1.7, wo='tisch', x=6, vorne=True)], 'tempo': .6}),
    'wegwerfen': ('wirft es in den Mülleimer', lambda d, z: {'hand_r': [38, 62], 'hand_r2': [39, 48], 'hand_l': [-20, 34], 'neigung': 2, 'neigung2': 8, 'dinge': [_t(d, 1.2, wo='rechts', haengt=True), _t('🗑️', 1.6, wo='boden', x=42)], 'tempo': .6}),
    'verbinden': ('steckt/hält es an das Ziel in der anderen Hand', lambda d, z: {'hand_r': [31, 56], 'hand_r2': [9, 56], 'hand_l': [-12, 54], 'ellbogen': 'unten', 'dinge': [_t(z or 'handy', 1.4, wo='links'), _t(d, 1.1, wo='rechts')], 'tempo': .6}),
    'vergleichen': ('vergleicht zwei Dinge, je eins pro Hand', lambda d, z: {'hand_r': [33, 72], 'hand_r2': [33, 60], 'hand_l': [-33, 60], 'hand_l2': [-33, 72], 'dinge': [_t(d, 1.5, wo='rechts'), _t(z or '❓', 1.5, wo='links')], 'tempo': .5}),
    'oeffnen': ('dreht/öffnet es', lambda d, z: {'hand_l': [-6, 45], 'hand_r': [-3, 63], 'hand_r2': [9, 63], 'ellbogen': 'unten', 'dinge': [_t(d, 1.4, wo='beide')], 'tempo': .9}),
    'spruehen': ('sprüht es auf das Ziel', lambda d, z: {'hand_r': [22, 60], 'hand_r2': [22, 62], 'hand_l': L_TISCH, 'geraet': 'tisch', 'effekt': 'nebel', 'dinge': [_t(d, 1.3, wo='rechts'), _t(z or 'brett', 1.5, wo='tisch', x=-12)], 'tempo': 1}),
    'aufhaengen': ('hängt es an die Kleiderstange', lambda d, z: {'hand_r': [30, 66], 'hand_r2': [38, 88], 'hand_l': [-21, 34], 'geraet': 'kleiderstange', 'dinge': [_t(d, 2, wo='rechts', haengt=True)], 'tempo': .45}),
}
# "mach:spueren:<körperteil>" – Hand an die Stelle, roter Punkt pulsiert
KOERPER = {'schulter': ([13, 63], [16, 64]), 'brust': ([5, 56], [2, 57]), 'bauch': ([6, 46], [0, 46]), 'nacken': ([12, 72], [9, 70]),
           'ruecken': ([10, 42], [14, 41]), 'ellbogen': ([14, 52], [21, 50]), 'handgelenk': ([10, 48], [17, 47]), 'huefte': ([10, 40], [14, 39]), 'knie': ([13, 31], [7, 20]),
           'augen': ([22, 83], [7, 91]), 'kopf': ([20, 93], [12, 97]), 'ohr': ([22, 85], [17, 90])}


def baustein(pose):
    """'mach:streuen:🧂>brett' -> (name, spec) oder None."""
    m = re.match(r'\s*mach:([a-zäöüß]+):([^>]+?)(?:\s*>\s*(.+?))?\s*$', pose, re.I) if isinstance(pose, str) else None
    if not m:
        return None
    b = m[1].lower().translate(str.maketrans({'ä': 'ae', 'ö': 'oe', 'ü': 'ue', 'ß': 'ss'}))
    d, z = m[2].strip(), (m[3] or '').strip() or None
    if b == 'spueren':
        k = d.lower().translate(str.maketrans({'ä': 'ae', 'ö': 'oe', 'ü': 'ue', 'ß': 'ss'}))
        if k not in KOERPER:
            return None
        h, p = KOERPER[k]
        c = {'hand_l': h, 'hand_l2': [h[0] - 2, h[1] + 1], 'hand_r': [24, 36] if k not in ('ellbogen', 'handgelenk') else [18, 46], 'effekt': 'puls', 'punkt': p, 'tempo': .7}
        if k in ('augen', 'kopf', 'ohr'):  # Hand von außen, Gesicht bleibt frei
            c.update(hand_r=h, hand_r2=[h[0] - 1, h[1] + 2], hand_l=[-21, 34], ellbogen='unten')
            del c['hand_l2']
        if k == 'knie':
            c.update(tief=6, neigung=8)
        return f'mach:spueren:{k}', c
    d, z = (x.lower() if x and x.lower() in DINGE else x for x in (d, z))
    if b not in BEWEGUNG or not (d in DINGE or ist_emoji(d)):
        return None
    if z and not (z in DINGE or ist_emoji(z)):
        z = None
    if b == 'schneiden' and d not in ('🔪', '✂️', '✂', '🪚', '🪓'):  # "schneiden:🧅" -> Messer in die Hand, Zwiebel aufs Brett
        d, z = '🔪', d if d not in ('brett', 'holzbrett') else z
    return f'mach:{b}:{d}' + (f'>{z}' if z else ''), BEWEGUNG[b][1](d, z)


# Welche Wörter im Skript ein gezeichnetes Ding rechtfertigen (sonst ist es nur ein Lückenbüßer, z. B. Pullover statt Krawatte)
WOERTER = {'pullover': 'pullover|pulli|shirt|hemd|kleid|wäsche|stoff|bluse|hoodie|oberteil|textil', 'waesche': 'wäsche|kleid|shirt|hemd|socke|stoff|textil|pullover',
           'flasche': 'flasche|wasser|trink|öl|essig|reiniger|spül|shampoo|flüssig|getränk', 'pfanne': 'pfanne|brat|koch', 'topf': 'topf|töpf|koch|nudel|suppe|wasser',
           'ladekabel': 'kabel|lade|akku|strom|handy', 'krawatte': 'krawatte|schlips|anzug|knoten'}


def passt(ding, text):
    return ding not in WOERTER or bool(re.search(WOERTER[ding], text, re.I))


def bau_liste():
    return '; '.join(f'{k} = {v[0]}' for k, v in BEWEGUNG.items()) + '; spueren = Hand an schmerzende/arbeitende Stelle, statt Ding eins von: ' + ', '.join(KOERPER)


FERTIG = {}  # in diesem Video benutzte Bausteine: name -> spec


def load():
    try:
        return json.load(open(FILE, encoding='utf8'))
    except (OSError, ValueError):
        return {'info': '', 'posen': {}}


def names():
    return list(load()['posen'])


def specs():
    return {**{k: v['c'] for k, v in load()['posen'].items()}, **FERTIG}


def nur_gym(c):
    return bool(c) and (c.get('geraet') in ('barren', 'stange', 'hantelstange', 'latzug', 'bank') or any(d['emoji'] in ('kurzhantel', '🏋️') for d in c.get('dinge', [])))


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
            b = baustein(ch.get('pose'))
            if b:
                FERTIG[b[0]] = b[1]
                ch['pose'] = b[0]
                self._ohne_doppel(visual)
                continue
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
            if not name and emoji:  # Entwurf gescheitert: Gegenstand wenigstens in der Hand zeigen
                b = baustein(f'mach:ansehen:{emoji}')
                FERTIG[b[0]] = b[1]
                ch['pose'] = b[0]
                self._ohne_doppel(visual)
        return visual

    @staticmethod
    def _ohne_doppel(visual):
        """Gegenstand ist schon in der Hand: kleines Symbol weg, dafür rückt die Kamera näher (Hook behält sein Symbol)."""
        if (visual.get('overlay') or {}).get('kind') == 'item' and not visual.get('hook') and len(visual.get('chars') or []) == 1:
            visual['overlay'] = None
