"""Eigene Beats im aktuellen Stil: python3 tools/beats.py drill|trap|bounce [ausgabe.mp3]

Alles selbst geschrieben und im Code erzeugt (keine Samples, keine fremden Melodien, also nichts für Content-ID).
Stil-Wissen (Tempo, Hi-Hat-Raster 3+3+2, 808-Lage F1–C2, Halbtakt-Snare) aus der Anleitung beats.md von
https://github.com/owoevan-dev/music-skill (MIT). Aufbau passend zum Video: sofort da, Atempause, bei ca. 75 % Finale.
"""
import subprocess, sys
import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

SR = 44100
rng = np.random.default_rng(28)
hz = lambda m: 440 * 2 ** ((np.asarray(m, float) - 69) / 12)
T_ = lambda d: np.arange(int(d * SR)) / SR


def filt(x, f, art):
    return sosfilt(butter(2, f, art, fs=SR, output='sos'), x)


class Spur:
    """Stereo-Spuren; pan -1..1; kleine Timing-/Lautstärke-Schwankung wie gespielt."""
    def __init__(s, dauer):
        s.n, s.bus = int(dauer * SR), {}

    def put(s, bus, t, x, g=1.0, pan=0.0, locker=0.0):
        L = s.bus.setdefault(bus, np.zeros((2, s.n)))
        a = int((t + rng.normal(0, locker)) * SR); a = max(a, 0)
        if a >= s.n:
            return
        x = x[:s.n - a] * g * (1 + rng.normal(0, .04) if locker else 1)
        w = (pan + 1) * np.pi / 4
        L[0, a:a + len(x)] += x * np.cos(w) * 1.414
        L[1, a:a + len(x)] += x * np.sin(w) * 1.414


# ------------------------------------------------------------------ Schlagzeug
def kick(d=.32, tief=48):
    t = T_(d); f = tief + 150 * np.exp(-t * 42) + 40 * np.exp(-t * 9)
    return np.tanh(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * 2.4) + filt(rng.standard_normal(len(t)), 2500, 'high') * np.exp(-t * 260) * .35


def snare(ton=196, d=.28, hart=1.0):
    t = T_(d); n = rng.standard_normal(len(t))
    k = np.sin(2 * np.pi * (ton + 60 * np.exp(-t * 60)) * t) * np.exp(-t * 26) * .8
    return np.tanh((k + filt(filt(n, 1400, 'high'), 9500, 'low') * np.exp(-t * 15) * .75) * 1.7 * hart)


def clap(d=.32):
    t = T_(d); n = filt(filt(rng.standard_normal(len(t)), 900, 'high'), 7500, 'low')
    e = sum(np.exp(-np.clip(t - o, 0, None) * r) * (t >= o) for o, r in ((0, 120), (.010, 120), (.021, 120), (.032, 17)))
    return n * e * .6


METALL = np.array([263, 400, 421, 474, 587, 845]) * 1.7
def hat(offen=False, d=None):
    t = T_(d or (.30 if offen else .07))
    x = sum(np.sign(np.sin(2 * np.pi * f * t + i)) for i, f in enumerate(METALL)) / 6 * .7 + rng.standard_normal(len(t)) * .35
    return filt(filt(x, 7200, 'high'), 7200, 'high') * np.exp(-t * (13 if offen else 62))


def rim():
    t = T_(.06); return (np.sin(2 * np.pi * 1720 * t) + .6 * np.sin(2 * np.pi * 2480 * t)) * np.exp(-t * 90)


def rolle(S, t, schlag, n, von=.25, bis=.7, pan=.15):
    for k in range(n):
        S.put('hat', t + k * schlag / n, hat(), von + (bis - von) * k / max(1, n - 1), pan)


# ------------------------------------------------------------------ Töne
def bass808(noten, dauer, zerr=2.2):
    """Eine durchgehende Stimme: noten = [(t, midi, länge, gleiten_ab_vorher)]. Phase läuft durch, daher echte Slides."""
    n = int(dauer * SR); f = np.zeros(n); h = np.zeros(n); punch = np.zeros(n); vor = None
    for t, m, l, gl in noten:
        a, b = int(t * SR), min(n, int((t + l) * SR))
        if a >= n:
            continue
        x = np.arange(b - a) / SR; ziel = float(hz(m))
        f[a:b] = ziel if not (gl and vor) else ziel * (vor / ziel) ** np.exp(-x / .035)
        e = np.exp(-x * .8) * np.minimum(1, (b - a - np.arange(b - a)) / (.018 * SR))
        h[a:b] = e if gl else e * np.minimum(1, x / .003)
        if not gl:
            punch[a:b] = 70 * np.exp(-x * 38)
        vor = ziel
    x = np.sin(2 * np.pi * np.cumsum(np.maximum(f, 20) + punch) / SR) * h
    o = np.tanh(x * zerr) + .16 * filt(np.tanh(x * 7), 220, 'high')  # Obertöne: auch auf dem Handy hörbar
    return filt(o, 3200, 'low')


def glocke(m, d=2.2, hell=2.4):
    t = T_(d); f = float(hz(m))
    return np.sin(2 * np.pi * f * t + hell * np.exp(-t * 5) * np.sin(2 * np.pi * f * 3.5 * t)) * np.exp(-t * 2.6) * np.minimum(1, t / .002)


def klavier(m, d=1.8, dunkel=2400):
    t = T_(d); f = float(hz(m)); x = np.zeros(len(t))
    for v in (-.0006, .0007):
        for k in range(1, 11):
            fk = f * k * np.sqrt(1 + .0005 * k * k) * (1 + v)
            if fk < 9000:
                x += np.sin(2 * np.pi * fk * t + k) * np.exp(-t * (1.1 + .55 * k)) / k ** 1.25
    x += filt(rng.standard_normal(len(t)), 1800, 'low') * np.exp(-t * 70) * .25
    return filt(x, dunkel, 'low') * np.minimum(1, t / .002) * np.minimum(1, (d - t) / .05)


def saege(m, t, vs=(-.005, -.002, .002, .006)):
    f = hz(m); return sum(2 * ((f * (1 + v) * t + i * .23) % 1) - 1 for i, v in enumerate(vs)) / len(vs)


def flaeche(ms, d, hell=1100, an=.5):
    t = T_(d); x = sum(saege(m, t) for m in ms) / len(ms)
    return filt(filt(x, hell, 'low'), 160, 'high') * np.minimum(1, t / an) * np.minimum(1, (d - t) / .4)


def chor(ms, d):
    """Dunkle ‚Uuh‘-Stimmen: Säge durch Vokal-Filter."""
    t = T_(d); x = sum(saege(m, t * (1 + .0006 * np.sin(5.1 * t))) for m in ms) / len(ms)
    y = sum(sosfilt(butter(2, [f / 1.18, f * 1.18], 'band', fs=SR, output='sos'), x) * g for f, g in ((390, 1), (870, .55), (2500, .12)))
    return y * np.minimum(1, t / .25) * np.minimum(1, (d - t) / .35) * 2


def blech(ms, d=.32, hell=2600):
    t = T_(d); x = sum(saege(m, t) for m in ms) / len(ms)
    e = np.minimum(1, t / .012) * np.minimum(1, (d - t) / .07)
    dunkel = filt(x, 700, 'low'); return np.tanh((dunkel + (filt(x, hell, 'low') - dunkel) * np.exp(-t * 5)) * 1.8) * e


def streicher(m, d=.2):
    t = T_(d); return filt(saege(m, t), 3400, 'low') * np.minimum(1, t / .008) * np.exp(-t * 9) * np.minimum(1, (d - t) / .02)


def zupf(m, d=.55):
    t = T_(d); f = float(hz(m)); q = np.tanh(3 * np.sin(2 * np.pi * f * t)) * .5 + .5 * np.sin(2 * np.pi * f * t)
    d_ = filt(q, 900, 'low'); return (d_ + (filt(q, 5200, 'low') - d_) * np.exp(-t * 16)) * np.exp(-t * 7) * np.minimum(1, t / .002)


def einschlag(d=2.6):
    t = T_(d); return np.sin(2 * np.pi * np.cumsum(34 + 60 * np.exp(-t * 7)) / SR) * np.exp(-t * 1.9) + filt(rng.standard_normal(len(t)), 1500, 'low') * np.exp(-t * 5) * .5


def anstieg(d):
    t = T_(d); q = t / d; n = rng.standard_normal(len(t)); return (filt(n, 3500, 'high') * q ** 2.5 + filt(n, [900, 2500], 'band') * q ** 1.6) * .5


# ------------------------------------------------------------------ Mischen
def hall(x, laenge, anteil, daempf=4200):
    n = int(laenge * SR); aus = []
    for k in range(2):
        ir = filt(np.random.default_rng(90 + k).standard_normal(n) * np.exp(-np.arange(n) / SR * 6.9 / laenge), daempf, 'low'); ir[:int(.014 * SR)] = 0
        ir /= np.sqrt((ir ** 2).sum()); aus.append(filt(fftconvolve(x[k], ir)[:x.shape[1]], 220, 'high'))
    return x + np.array(aus) * anteil


def echo(x, zeit, anteil):
    y = x.copy(); d = int(zeit * SR)
    for k in range(1, 4):
        q = np.roll(x, k * d, 1); q[:, :k * d] = 0; y += (q[::-1] if k % 2 else q) * anteil ** k
    return y


def mischen(S, pegel, datei):
    """pegel: bus -> (dBFS-Spitzen-RMS, Hochpass, Hall (Länge, Anteil) | None, Echo (Zeit, Anteil) | None)"""
    aus = np.zeros((2, S.n))
    for b, (db, tief, h, e) in pegel.items():
        if b not in S.bus:
            continue
        x = filt(S.bus[b], tief, 'high') if tief else S.bus[b]
        fen = np.sqrt(np.convolve((x ** 2).mean(0), np.ones(SR // 5) / (SR // 5), 'same'))
        x = x * 10 ** (db / 20) / (np.percentile(fen[fen > 1e-5], 90) + 1e-9)
        x = echo(x, *e) if e else x
        aus += hall(x, *h) if h else x
    tiefm = filt(aus.mean(0), 120, 'low'); aus = np.array([filt(c, 120, 'high') + tiefm for c in aus])  # Bass immer in der Mitte
    aus = np.tanh(aus * 1.25) / np.tanh(1.25)
    f = int(1.2 * SR); aus[:, -f:] *= np.linspace(1, 0, f)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-af', 'loudnorm=I=-14:TP=-1.2:LRA=9',
                    '-ar', str(SR), '-b:a', '192k', datei], input=aus.T.astype(np.float32).tobytes(), check=True)


def teil(i, plan):
    """plan: [(takte, name), …] -> (name, takt im Teil, takte)"""
    for n, name in plan:
        if i < n:
            return name, i, n
        i -= n
    return plan[-1][1], i, 99


# ------------------------------------------------------------------ 1) DRILL – dunkel, lauernd (g-Moll, 142)
def drill(datei):
    bpm, plan = 142, [(12, 'voll'), (4, 'pause'), (12, 'voll'), (4, 'spannung'), (14, 'finale')]
    b = 60 / bpm; takt = 4 * b; nb = sum(n for n, _ in plan); D = nb * takt + 1.5; S = Spur(D)
    grund, akk = [31, 39, 36, 38], [[55, 58, 62], [51, 55, 58], [55, 60, 63], [54, 57, 62]]  # Gm Es Cm D
    melo = [[(0, 74), (1.5, 70), (2.5, 69), (3, 67)], [(0, 70), (1.5, 67), (3, 74)], [(0, 75), (1.5, 72), (2.5, 70), (3, 67)], [(0, 69), (1.5, 66), (2.5, 69), (3, 62)]]
    bass = []
    for i in range(nb):
        t0, k = i * takt, i % 4; name, j, n = teil(i, plan); d = name in ('voll', 'finale')
        S.put('chor', t0, chor(akk[k], takt + .3), 1 if name != 'voll' or j >= 4 else .55)
        for o, m in melo[k]:
            S.put('klav', t0 + o * b, klavier(m), .9, -.15, .004)
            S.put('klav', t0 + o * b, klavier(m - 12, 1.4), .45, .1, .004)
        if name == 'finale' or (name == 'voll' and j >= 8):
            for o, m in ((.75, akk[k][2] + 12), (2, akk[k][1] + 24), (3.5, akk[k][0] + 24)):
                S.put('glo', t0 + o * b, glocke(m), .8, .45, .004)
        if d:
            g = grund[k]
            S.put('drm', t0, kick()); S.put('drm', t0 + 2.75 * b, kick(), .85)
            if i % 2: S.put('drm', t0 + 1.25 * b, kick(), .7)
            sn = 3 if i % 2 else 2  # Snare wandert jeden 2. Takt von der 3 auf die 4
            S.put('sn', t0 + sn * b, snare()); S.put('sn', t0 + sn * b, clap(), .8)
            S.put('perc', t0 + 1.5 * b, rim(), .7, -.5, .003); S.put('perc', t0 + 3.5 * b, rim(), .5, .5, .003)
            for h in (0, .75, 1.5, 2, 2.75, 3.5):  # 3+3+2
                S.put('hat', t0 + h * b, hat(), .75 if h in (0, 2) else .5, .15, .002)
            if j % 4 == 1: rolle(S, t0 + 1 * b, b / 2, 3)
            if j % 4 == 3: rolle(S, t0 + 3.25 * b, b * .75, 6)
            if j % 2 == 0: S.put('hat', t0 + 2.5 * b, hat(True), .4, .2)
            hoch = 12 if j % 4 == 3 else 7
            bass += [(t0, g, 1.6 * b, False), (t0 + 1.75 * b, g, .9 * b, False), (t0 + 2.75 * b, g + hoch, .5 * b, True), (t0 + 3.25 * b, g, .7 * b, True)]
            if j == 0: S.put('fx', t0, einschlag(), 1)
        elif name == 'pause':
            bass.append((t0, grund[k], 3.6 * b, False))
            for h in range(4): S.put('hat', t0 + h * b, hat(), .35, .15)
        else:  # spannung: Herzschlag, dann Anstieg ins Finale
            S.put('drm', t0, kick(.4, 42), .7); S.put('drm', t0 + .5 * b, kick(.4, 42), .45)
            if j == n - 2: S.put('auf', t0, anstieg(2 * takt - .12), 1)
            if j == n - 1:
                for q in range(8): S.put('sn', t0 + 2 * b + q * b / 4 * .96, snare(170 + q * 9, .15), .25 + q * .07)
    S.bus['808'] = np.tile(bass808(bass, D)[:S.n], (2, 1))
    mischen(S, {'808': (-13, 28, None, None), 'drm': (-14.5, 32, None, None), 'sn': (-18, 140, (.7, .18), None), 'hat': (-29, 5000, None, None), 'perc': (-31, 600, (.9, .3), None),
                'klav': (-19, 200, (2.0, .5), (b * .75, .32)), 'glo': (-26, 400, (2.6, .7), (b * .75, .4)), 'chor': (-24, 200, (2.4, .5), None), 'fx': (-19, 28, (2, .3), None), 'auf': (-27, 500, (1.2, .3), None)}, datei)


# ------------------------------------------------------------------ 2) TRAP – groß, siegreich (f-Moll, 148, Halbtakt)
def trap(datei):
    bpm, plan = 148, [(12, 'voll'), (4, 'pause'), (12, 'voll'), (4, 'spannung'), (16, 'finale')]
    b = 60 / bpm; takt = 4 * b; nb = sum(n for n, _ in plan); D = nb * takt + 1.5; S = Spur(D)
    grund, akk = [29, 32, 34, 36], [[53, 56, 60], [56, 60, 63], [58, 61, 65], [55, 60, 64]]  # Fm As Bbm C
    fig = [0, 2, 1, 2, 0, 2, 1, 2]; bass = []
    ruf = [(0, 0), (.75, 0), (1.5, 1)]
    for i in range(nb):
        t0, k = i * takt, i % 4; name, j, n = teil(i, plan); d = name in ('voll', 'finale'); A = akk[k]
        for q in range(8):  # laufende Streicher-Achtel
            S.put('str', t0 + q * b / 2, streicher(A[fig[q]] + 12), .9 if q % 4 == 0 else .6, -.35 if q % 2 else .35, .003)
        S.put('fl', t0, flaeche([x + 12 for x in A], takt + .3, 1500 if name == 'finale' else 950, .15), 1)
        if d:
            if j % 2 == 0 or name == 'finale':
                for o, s in ruf: S.put('ble', t0 + o * b, blech(([A[1] - 12, A[2] - 12, A[0]] if s else [x - 12 for x in A]) + [A[0] - 24], .3 if o < 1.5 else .75), 1 if o != .75 else .8, 0, .002)
            S.put('drm', t0, kick()); S.put('drm', t0 + 1.5 * b, kick(), .85)
            if j % 2: S.put('drm', t0 + 3.5 * b, kick(), .75)
            S.put('sn', t0 + 2 * b, snare(180, .32)); S.put('sn', t0 + 2 * b, clap(), .9)
            for q in range(8):
                if q == 7 and j % 2: rolle(S, t0 + 3.5 * b, b / 2, 4 if j % 4 == 1 else 6)
                elif q == 3 and j % 4 == 2: rolle(S, t0 + 1.5 * b, b / 2, 3)
                else: S.put('hat', t0 + q * b / 2, hat(), .7 if q % 2 == 0 else .45, -.12, .002)
            g = grund[k]
            bass += [(t0, g, 1.35 * b, False), (t0 + 1.5 * b, g, 1.7 * b, False), (t0 + 3.25 * b, g + 7, .7 * b, j % 2 == 1)]
            if name == 'finale':
                for o, m in [[(0, 72), (1, 75), (2, 77), (3, 75)], [(0, 80), (1.5, 79), (3, 75)], [(0, 77), (1, 80), (2, 82), (3, 80)], [(0, 79), (1.5, 76), (3, 72)]][k]:
                    S.put('lead', t0 + o * b, flaeche([m, m + 12], 1.2 * b, 3200, .02), 1, 0, .003)
            if j == 0: S.put('fx', t0, einschlag(), 1)
        elif name == 'pause':
            bass.append((t0, grund[k], 3.7 * b, False)); S.put('sn', t0 + 2 * b, clap(), .5)
        else:
            for q in range(4): S.put('drm', t0 + q * b, kick(.4, 40), .35 + .1 * j)
            if j == n - 2: S.put('auf', t0, anstieg(2 * takt - .12), 1)
            if j == n - 1:
                for q in range(12): S.put('sn', t0 + b + q * b / 4 * .97, snare(160 + q * 7, .14), .2 + q * .055)
    S.bus['808'] = np.tile(bass808(bass, D, 2.6)[:S.n], (2, 1))
    mischen(S, {'808': (-13.5, 26, None, None), 'drm': (-14.5, 32, None, None), 'sn': (-17.5, 140, (.9, .22), None), 'hat': (-29.5, 5000, None, None), 'str': (-23, 250, (1.6, .4), None),
                'ble': (-19, 90, (1.8, .35), None), 'fl': (-27, 200, (2.2, .5), None), 'lead': (-22.5, 300, (2.0, .45), (b * .75, .25)), 'fx': (-19, 28, (2, .3), None), 'auf': (-27, 500, (1.2, .3), None)}, datei)


# ------------------------------------------------------------------ 3) BOUNCE – frech, tanzbar (a-Moll, 136, Jersey-Club-Kick)
def bounce(datei):
    bpm, plan = 136, [(12, 'voll'), (4, 'pause'), (12, 'voll'), (4, 'spannung'), (12, 'finale')]
    b = 60 / bpm; takt = 4 * b; nb = sum(n for n, _ in plan); D = nb * takt + 1.5; S = Spur(D)
    grund, akk = [33, 29, 36, 31], [[57, 60, 64], [57, 60, 65], [55, 60, 64], [55, 59, 62]]  # Am F C G
    riff = [[(0, 76), (.5, 76), (1.25, 79), (2, 76), (2.75, 74), (3.25, 72)], [(0, 77), (.5, 76), (1.25, 72), (2, 69), (2.75, 72)],
            [(0, 76), (.5, 76), (1.25, 79), (2, 84), (2.75, 79), (3.25, 76)], [(0, 74), (.5, 74), (1.25, 71), (2, 74), (2.75, 79), (3.5, 74)]]
    bass = []
    for i in range(nb):
        t0, k = i * takt, i % 4; name, j, n = teil(i, plan); d = name in ('voll', 'finale')
        for o, m in riff[k]:
            S.put('zup', t0 + o * b, zupf(m), 1, -.2, .003)
            if name == 'finale': S.put('glo', t0 + o * b, glocke(m + 12, .8, 1.4), .7, .3, .003)
        for o in ((.5, 1.5, 2.5, 3.5) if name != 'spannung' else (0,)):
            S.put('fl', t0 + o * b, flaeche([x + 12 for x in akk[k]], b * (.42 if name != 'spannung' else 3.9), 2000, .01), .9 if name != 'spannung' else .4)
        if d:
            for o, v in ((0, 1), (1, .9), (2, 1), (2.75, .85), (3.5, .85)): S.put('drm', t0 + o * b, kick(.26, 52), v)  # Bounce-Muster
            for o in (1, 3): S.put('sn', t0 + o * b, clap()); S.put('sn', t0 + o * b, snare(210, .2, .7), .45)
            for q in range(8): S.put('hat', t0 + q * b / 2, hat(q % 2 == 1, .13 if q % 2 else None), .6 if q % 2 else .4, .12, .002)
            if j % 4 == 3: rolle(S, t0 + 3.5 * b, b / 2, 4)
            for o in (.75, 1.75, 3.25): S.put('perc', t0 + o * b, rim(), .6, -.4 if o < 2 else .4, .003)
            g = grund[k]; bass += [(t0, g, .8 * b, False), (t0 + 1 * b, g, .8 * b, False), (t0 + 2 * b, g, .65 * b, False), (t0 + 2.75 * b, g + 12, .6 * b, True), (t0 + 3.5 * b, g, .45 * b, False)]
            if j == 0: S.put('fx', t0, einschlag(1.6), .8)
        elif name == 'pause':
            for o in (1, 3): S.put('sn', t0 + o * b, clap(), .7)
            bass.append((t0, grund[k], 3.5 * b, False))
        else:
            S.put('drm', t0, kick(.4, 44), .7)
            if j == n - 2: S.put('auf', t0, anstieg(2 * takt - .12), 1)
            if j >= n - 2:
                for q in range(4 if j == n - 2 else 8): S.put('sn', t0 + q * (b if j == n - 2 else b / 2) * .98, clap(), .35 + .05 * q)
    S.bus['808'] = np.tile(bass808(bass, D, 1.7)[:S.n], (2, 1))
    mischen(S, {'808': (-14, 28, None, None), 'drm': (-13.5, 34, None, None), 'sn': (-18, 200, (.6, .18), None), 'hat': (-29, 5000, None, None), 'perc': (-31, 600, (.7, .25), None),
                'zup': (-19.5, 220, (1.2, .3), (b * .75, .28)), 'glo': (-26, 500, (1.8, .4), None), 'fl': (-25, 250, (1.3, .3), None), 'fx': (-21, 28, (1.5, .3), None), 'auf': (-27, 500, (1.2, .3), None)}, datei)


if __name__ == '__main__':
    n = sys.argv[1]
    {'drill': drill, 'trap': trap, 'bounce': bounce}[n](sys.argv[2] if len(sys.argv) > 2 else f'{n}.mp3')
