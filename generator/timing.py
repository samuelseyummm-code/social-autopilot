"""Align the known script to whisper word timestamps.

Usage: python3 timing.py skript.txt build/words_new.json build/words_ref.json
  - writes build/captions.json  (caption chunks with the script's exact spelling)
  - writes build/warp.json      (pairs [new_time, ref_time] so scenes designed for the
                                 reference voice stay in sync with any new voice)
"""
import json, re, sys, difflib

DISPLAY = {'dreißig': '30'}


def norm(w):
    return re.sub(r'[^a-zäöüß0-9]', '', w.lower())


def whisper_words(path):
    d = json.load(open(path))
    return [(s['offsets']['from'] / 1000, s['offsets']['to'] / 1000, s['text'].strip())
            for s in d['transcription'] if s['text'].strip()]


def align(script, ww):
    """Return list of (start, end) for every script token."""
    a = [norm(w) for w in script]
    b = [norm(w[2]) for w in ww]
    times = [None] * len(script)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal' or (tag == 'replace' and i2 - i1 == j2 - j1):
            for k in range(i2 - i1):
                times[i1 + k] = (ww[j1 + k][0], ww[j1 + k][1])
        elif tag == 'replace' and j2 > j1:  # spread the whisper span over the script words
            s, e = ww[j1][0], ww[j2 - 1][1]
            n = i2 - i1
            for k in range(n):
                times[i1 + k] = (s + (e - s) * k / n, s + (e - s) * (k + 1) / n)
    # fill gaps (deleted words) by interpolation
    for i, t in enumerate(times):
        if t is None:
            prev = next((times[j][1] for j in range(i - 1, -1, -1) if times[j]), 0)
            times[i] = (prev, prev + 0.2)
    return times


def main(script_path, new_path, ref_path):
    script = open(script_path, encoding='utf8').read().split()
    new = align(script, whisper_words(new_path))
    ref = align(script, whisper_words(ref_path))

    words = [{'s': s, 'e': e, 'w': DISPLAY.get(norm(w), w)} for w, (s, e) in zip(script, new)]
    groups, cur = [], []
    for x in words:
        cur.append(x)
        if len(cur) == 3 or x['w'][-1] in '.,:!?' or (len(cur) == 2 and len(cur[0]['w']) + len(cur[1]['w']) > 14):
            groups.append(cur); cur = []
    if cur:
        groups.append(cur)
    for i, g in enumerate(groups):
        g[-1]['gend'] = groups[i + 1][0]['s'] if i + 1 < len(groups) else g[-1]['e'] + 0.6
    json.dump(groups, open('build/captions.json', 'w'), ensure_ascii=False)

    warp = [[0, 0]] + [[n[0], r[0]] for n, r in zip(new, ref)]
    warp.append([new[-1][1] + 5, ref[-1][1] + 5])
    # keep it monotonic
    clean = [warp[0]]
    for p in warp[1:]:
        if p[0] > clean[-1][0] and p[1] >= clean[-1][1]:
            clean.append(p)
    json.dump(clean, open('build/warp.json', 'w'))
    print(f'{len(script)} words, {len(groups)} caption chunks, {len(clean)} warp points')


if __name__ == '__main__':
    main(*sys.argv[1:4])
