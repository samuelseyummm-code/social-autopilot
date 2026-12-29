"""Tauscht in fertigen, noch nicht veröffentlichten Videos die Musik aus. Bild bleibt unverändert.

Die alte Musik ist bekannt (Generator: music.mjs, Mischung in render_auto.mjs). Darum wird sie phasengenau
abgezogen: Stimme UND Soundeffekte bleiben erhalten. Klappt das nicht gut genug, bricht das Werkzeug ab und ändert nichts.

Auftrag: data/musik_tausch.json  {"<post-id>": "<key aus tracks.json>", ...}
Danach: neues Video in Drive, posts.yaml + drive_index zeigen darauf, TikTok wird bei Buffer neu eingeplant.
Die alten Buffer-Posts stehen in data/musik_tausch_ergebnis.json und müssen gelöscht werden.
"""
import json, os, shutil, subprocess, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
MUSIC = ROOT / 'generator' / 'music'
SR = 48000
INFO = {}
ALT = ['eigen-gym-episch-161bpm.mp3', 'eigen-gym-oldschool-90bpm.mp3']


def run(*a, **k):
    return subprocess.run([str(x) for x in a], check=True, **k)


def laden(pfad, ch=1):
    raw = run('ffmpeg', '-v', 'error', '-i', pfad, '-vn', '-ac', ch, '-ar', SR, '-f', 'f32le', '-', capture_output=True).stdout
    x = np.frombuffer(raw, np.float32).astype(float)
    return x if ch == 1 else x.reshape(-1, ch)


def musikspur(track, dur, niche='gym'):
    """Genau die Spur, die der Generator unterlegt (gleicher Code)."""
    js = (f"import {{renderMusic}} from {json.dumps((ROOT / 'generator/music.mjs').as_uri())};import fs from 'fs';"
          f"const L=renderMusic({json.dumps(niche)},{dur},{SR},{json.dumps(track)});fs.writeFileSync('/tmp/spur.f32',Buffer.from(L.buffer,L.byteOffset,L.byteLength));")
    assert (MUSIC / niche / track).is_file(), f'{track} fehlt'
    run('node', '--input-type=module', '-e', js, stdout=subprocess.DEVNULL)
    return np.fromfile('/tmp/spur.f32', np.float32).astype(float)


def versatz(x, m):
    """Verschiebung in Samples (mit Nachkommastelle) + Stärke der Übereinstimmung."""
    n = 1 << int(np.ceil(np.log2(len(x) + len(m))))
    X, M = np.fft.rfft(x, n), np.fft.rfft(m, n)
    f = np.fft.rfftfreq(n, 1 / SR); w = (f > 60) & (f < 9000)
    c = np.fft.irfft(X * np.conj(M) * w / (np.abs(M) + 1e-3 * np.abs(M).max()), n)
    lim = 4800; z = np.concatenate([c[-lim:], c[:lim]]); k = int(np.argmax(np.abs(z)))
    a, b, d = np.abs(z[k - 1:k + 2]) if 0 < k < len(z) - 1 else (0, 1, 0)
    return k - lim + .5 * (a - d) / (a - 2 * b + d + 1e-12), float(abs(z[k]) / (np.std(z) + 1e-12))


def schieben(m, d, n):
    N = 1 << int(np.ceil(np.log2(max(len(m), n) + 9600)))
    f = np.fft.rfftfreq(N)
    return np.fft.irfft(np.fft.rfft(m, N) * np.exp(-2j * np.pi * f * d), N)[:n]


def abziehen(x, m, W=2048, H=512):
    """Zieht die bekannte Musik ab; Pegel wird über die Zeit (loudnorm, Pause vor der Auflösung) mitgeschätzt."""
    win = np.hanning(W + 1)[:-1]; n = len(x); P = W
    xp, mp = np.pad(x, (P, P + W)), np.pad(m, (P, P + W))
    idx = np.arange(0, len(xp) - W, H)
    X = np.stack([np.fft.rfft(xp[i:i + W] * win) for i in idx]); M = np.stack([np.fft.rfft(mp[i:i + W] * win) for i in idx])
    f = np.fft.rfftfreq(W, 1 / SR); nutz = (f > 40) & (f < 14000)
    # robust: Punkte mit viel Stimme/Effekt zählen wenig
    g = np.full(len(idx), np.median(np.abs(X[:, nutz])) / (np.median(np.abs(M[:, nutz])) + 1e-9))
    kern = np.hanning(35); kern /= kern.sum()
    for _ in range(8):
        R = np.abs(X - g[:, None] * M); s = .3 * g[:, None] * np.abs(M) + 1e-7
        G = 1 / (1 + (R / s) ** 2) * nutz / (np.abs(M) ** 1 + 1e-6)
        zz = np.convolve((G * np.real(X * np.conj(M))).sum(1), kern, 'same'); nn = np.convolve((G * np.abs(M) ** 2).sum(1), kern, 'same')
        g = np.clip(zz / (nn + 1e-12), 0, None)
    # langsame Klangkorrektur je Frequenz (AAC, Resampler)
    A = 1 / (1 + (np.abs(X - g[:, None] * M) / (.3 * g[:, None] * np.abs(M) + 1e-7)) ** 2); gm = g[:, None] * M
    eq = (A * X * np.conj(gm)).sum(0) / ((A * np.abs(gm) ** 2).sum(0) + 1e-9)
    eq = np.where((np.abs(eq) > .5) & (np.abs(eq) < 1.5), eq, 1)
    Y = X - gm * eq
    y = np.zeros(len(xp)); nrm = np.zeros(len(xp))
    for i, F in zip(idx, Y):
        y[i:i + W] += np.fft.irfft(F, W) * win; nrm[i:i + W] += win ** 2
    y = (y / np.maximum(nrm, 1e-6))[P:P + n]
    # Messung: wie viel Musik steckt noch drin? (Übereinstimmung mit der Musik vorher/nachher)
    def anteil(Z):
        s2 = 1 / (1 + (np.abs(Z) / (np.abs(gm) + 1e-9)) ** 2)
        return np.abs((s2 * Z * np.conj(gm)).sum(1)) / ((s2 * np.abs(gm) ** 2).sum(1) + 1e-12)
    ok = g > .3 * np.median(g)
    # leise Stellen (keine Stimme): Pegel vorher/nachher
    e0 = np.sqrt((np.abs(X) ** 2).mean(1)); e1 = np.sqrt((np.abs(Y) ** 2).mean(1)); q = ok & (e0 < np.percentile(e0[ok], 15))
    daempfung = float(20 * np.log10(np.median(e0[q]) / np.median(e1[q]))) if q.any() else 0.0
    return y, g, daempfung


def stimme_und_effekte(video, work):
    x = laden(video); best = None
    for t in ALT:
        m = musikspur(t, len(x) / SR); d, s = versatz(x, m)
        print(f'  Vergleich {t}: Versatz {d:.2f}, Stärke {s:.0f}', flush=True)
        if best is None or s > best[0]: best = (s, t, m, d)
    s, t, m, d = best
    y, g, db = abziehen(x, schieben(m, d, len(x)))
    print(f'  alte Musik: {t}, in Sprechpausen um {db:.1f} dB leiser', flush=True)
    f = lambda z: [round(float(20 * np.log10(np.percentile([np.sqrt((z[i:i + 4800] ** 2).mean()) for i in range(0, len(z) - 4800, 4800)], p) + 1e-7)), 1) for p in (5, 20, 50)]
    INFO.update(alt=t, staerke=round(s), versatz=round(d, 2), daempfung_db=round(db, 1), pegel=[round(float(v), 3) for v in np.percentile(g, [5, 50, 95])],
                leise_vorher=f(x), leise_nachher=f(y), staerke_nachher=round(versatz(y, schieben(m, d, len(y)))[1]))
    print('  ', INFO, flush=True)
    return y, g, db, t


def mischen(y, g, track, dur, video, out):
    """Neue Musik mit demselben Pegelverlauf wie die alte (inkl. Pause vor der Auflösung)."""
    m = musikspur(track, dur)[:len(y)]; m = np.pad(m, (0, len(y) - len(m)))
    huell = np.interp(np.arange(len(y)), np.arange(len(g)) * 512 - 1024, g)
    L = y + m * huell
    (L * .7).astype(np.float32).tofile('/tmp/neu.f32')
    run('ffmpeg', '-v', 'error', '-y', '-i', video, '-f', 'f32le', '-ar', SR, '-ac', 1, '-i', '/tmp/neu.f32', '-filter_complex',
        '[1:a]aformat=channel_layouts=stereo,loudnorm=I=-14:TP=-1.5:LRA=7[a]', '-map', '0:v', '-map', '[a]', '-c:v', 'copy',
        '-c:a', 'aac', '-b:a', '192k', '-ar', SR, '-movflags', '+faststart', '-t', f'{dur:.3f}', out)


def dauer(p):
    return float(run('ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=duration', '-of', 'csv=p=0', p, capture_output=True, text=True).stdout.strip().strip(','))


def main():
    import yaml, drive, tiktok, post_due
    from common import LOG_FILE, POSTS_FILE, load_json, now, save_json
    auftrag = json.loads((ROOT / 'data/musik_tausch.json').read_text())
    T = {t['key']: t['file'] for t in json.loads((MUSIC / 'tracks.json').read_text())['gym']}
    erg_p = ROOT / 'data/musik_tausch_ergebnis.json'; erg = load_json(erg_p, {})
    posts = yaml.safe_load(POSTS_FILE.read_text(encoding='utf8')); log = load_json(LOG_FILE, [])
    work = Path('/tmp/swap'); work.mkdir(exist_ok=True)
    for p in posts:
        pid = p['id']
        if pid not in auftrag or erg.get(pid, {}).get('fertig'): continue
        due = post_due.due_time(p)
        if p.get('skip') or due <= now() or any(e['id'] == pid and e['platform'] == 'youtube' and e['status'] == 'ok' for e in log):
            print(f'{pid}: schon veröffentlicht oder übersprungen'); continue
        print(pid, '->', auftrag[pid], flush=True)
        src, out = work / f'{pid}.mp4', work / f'{pid}_neu.mp4'
        drive.download(p['drive_id'], src)
        y, g, db, alt = stimme_und_effekte(src, work)
        if db < 12 and not (INFO['staerke'] > 12 and INFO['staerke_nachher'] < INFO['staerke'] / 3 and db >= 6):
            print(f'{pid}: alte Musik nur {db:.1f} dB leiser – nichts geändert'); erg[pid] = {'abgebrochen': True, **INFO}; save_json(erg_p, erg); continue
        mischen(y, g, T[auftrag[pid]], dauer(src), src, out)
        assert abs(dauer(out) - dauer(src)) < .1 and out.stat().st_size > .8 * src.stat().st_size
        erg[pid] = {**INFO, 'neu': T[auftrag[pid]], 'drive_alt': p['drive_id']}
        if os.environ.get('NUR_TEST'):
            continue
        res = drive.upload(out, f"Geplant/{p['niche']}", f'{pid}.mp4')
        text = POSTS_FILE.read_text(encoding='utf8'); assert text.count(p['drive_id']) == 1
        POSTS_FILE.write_text(text.replace(p['drive_id'], res['id']), encoding='utf8')
        idx = drive.index(); idx.setdefault(pid, {}).update(id=res['id'], url=res.get('webViewLink'), status='geplant', folder=f"Geplant/{p['niche']}"); drive.save_index(idx)
        try: drive.move(erg[pid]['drive_alt'], 'Ersetzt/alte Musik')
        except Exception as e: print('  altes Video nicht verschoben:', str(e)[:100])
        p['drive_id'] = res['id']; erg[pid]['drive_neu'] = res['id']
        for e in log:   # TikTok: erst neu einplanen, der alte Buffer-Post wird danach gelöscht
            if e['id'] == pid and e['platform'] == 'tiktok' and e.get('scheduled') and e['status'] == 'ok':
                neu = tiktok.post(post_due.with_learned_hashtags(p), due)
                erg[pid].update(buffer_alt=e['buffer_post_id'], buffer_neu=neu['buffer_post_id']); e.update(neu, at=now().isoformat()); save_json(LOG_FILE, log)
        erg[pid]['fertig'] = True; save_json(erg_p, erg)
    save_json(erg_p, erg); print(json.dumps(erg, indent=1))


if __name__ == '__main__':
    main()
