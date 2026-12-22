"""Test mit echter KI: entwirft neue Posen und speichert die Testbilder (kein Video, kein Posting)."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'generator'))
import make_video as m, posen
os.makedirs('test', exist_ok=True)
wuensche = [w.strip() for w in os.environ['WUENSCHE'].split(';') if w.strip()]
for i, w in enumerate(wuensche):
    ort, _, text = w.partition(':')
    t0 = time.time()
    name, ersatz = posen.design(m.gemini_json, text.strip(), ort.strip(), 'athlet', m.STORY_POSES, t0 + 600)
    print(f'ERGEBNIS „{text}“: {name or "nicht geschafft, Symbol " + str(ersatz)} ({time.time() - t0:.0f} s)', flush=True)
    if name:
        for k, b in enumerate(posen.stills(posen.specs()[name], ort.strip(), 'athlet')):
            open(f'test/{i}_{name}_{k}.jpg', 'wb').write(b)
