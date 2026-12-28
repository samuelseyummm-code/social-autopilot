"""Test der Jury: schreibt für ein altes Thema 3 Skript-Kandidaten und lässt die Jury wählen (kein Video, kein Posting)."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'generator'))
import make_video as m
niche, topic = os.environ['NICHE'], os.environ['TOPIC']
cands, feedback = [], None
import time
t0 = time.time()
for attempt in range(8):
    if len(cands) >= 3 or (cands and time.time() - t0 > m.SCRIPT_BUDGET):
        break
    raw = m.write_script(niche, topic, feedback, None, 'story')
    if isinstance(raw, list):
        raw = next((x for x in raw if isinstance(x, dict) and 'scenes' in x), None)
    if not isinstance(raw, dict) or not raw.get('scenes'):
        continue
    raw['scenes'] = [x for x in raw['scenes'] if isinstance(x, dict) and isinstance(x.get('visual'), dict) and str(x.get('say', '')).strip()]
    sc = m.fill_verses(raw, niche)
    fad = m.langweilig(sc) if niche == 'gym' else []
    print('  zu langweilig:' if fad else '  Spannungs-Regeln erfüllt', '; '.join(fad), file=sys.stderr)
    if fad and attempt < 5:
        feedback = 'Zu langweilig! ' + '; '.join(fad) + '. Halte die DRAMATURGIE genau ein.'; continue
    rv = m.review(niche, sc)
    if rv.get('ok'):
        cands.append(sc); feedback = m.HOOK_STYLES[(len(cands) - 1) % len(m.HOOK_STYLES)]
        print(f'Kandidat {len(cands) - 1}: {sc["title"]}\n  Einstieg: ' + ' '.join(s['say'] for s in sc['scenes'][:2]), file=sys.stderr)
    else:
        feedback = '; '.join(rv.get('problems', []))
best = m.pick_best(cands, niche)
os.makedirs('jury', exist_ok=True)
json.dump({'kandidaten': cands, 'gewinner': best['title']}, open('jury/ergebnis.json', 'w'), ensure_ascii=False, indent=1)
