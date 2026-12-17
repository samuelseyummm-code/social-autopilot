/* motion.js: the direction sheet as maths. Everything here is a pure function of time, so frame 200 is the same
   frame whether you play up to it, scrub to it or render it alone. Runs in the browser and in Node (the checker). */
(function (G) {
  const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, k) => a + (b - a) * k;
  const EASE = {
    soft: (p) => p * p * p * (p * (p * 6 - 15) + 10),                                  // eases in and out, gentle. Cameras, light, big things
    io: (p) => p < .5 ? 4 * p * p * p : 1 - (-2 * p + 2) ** 3 / 2,                     // eases in and out, with intent. Most moves
    snap: (p) => p < .5 ? 16 * p ** 5 : 1 - (-2 * p + 2) ** 5 / 2,                     // slow, very fast, slow. Switches, lids
    in: (p) => p * p * p,                                                              // gathers speed and leaves. Exits only
    out: (p) => 1 - (1 - p) ** 4,                                                      // arrives and settles. Entrances
    launch: (p) => { const a = .26, n = 2.1, v = n / ((1 - a) + n * a / 3); return p < a ? v * p ** 3 / (3 * a * a) : cl(v * a / 3 + (1 - v * a / 3) * (1 - (1 - (p - a) / (1 - a)) ** n)); }, // bursts out, coasts to rest
    fall: (p) => p * p,                                                                // gravity: lands at full speed. Needs a hit sound
    settle: (p) => 1 - Math.exp(-6.2 * p) * Math.cos(p * 9) * (1 - p),                 // arrives a touch far, comes back. Heavy things
    hold: (p) => p >= 1 ? 1 : 0,                                                       // a cut
    steady: (p) => p,                                                                  // one constant speed. Only machines: give a `why`
    flow: null,                                                                        // passes through the key without stopping (camera)
  };
  const hex = (h) => { const s = h.replace('#', ''), f = s.length === 3 ? [...s].map((c) => c + c).join('') : s; return [0, 2, 4].map((i) => parseInt(f.slice(i, i + 2), 16)); };
  const isCol = (v) => typeof v === 'string' && v[0] === '#';
  const mix = (a, b, k) => typeof a === 'number' ? lerp(a, b, k) : Array.isArray(a) ? a.map((x, i) => lerp(x, b[i], k))
    : isCol(a) ? '#' + hex(a).map((x, i) => Math.round(Math.sqrt(lerp(x * x, hex(b)[i] ** 2, cl(k)))).toString(16).padStart(2, '0')).join('') : (k >= 1 ? b : a);
  const dist = (a, b) => typeof a === 'number' ? Math.abs(a - b) : Array.isArray(a) ? Math.hypot(...a.map((x, i) => x - b[i])) : isCol(a) ? dist(hex(a), hex(b)) / 255 : +(a !== b);

  // keys [{t, v, ease, pull, wind, ...}] → a function of time. `pull` winds back before the move by that share of the distance.
  function track(keys, defEase = 'io') {
    const K = keys.map((k) => ({ ...k })); for (let i = 1; i < K.length; i++) if (K[i].t < K[i - 1].t) throw Error('keys out of order at t=' + K[i].t);
    const num = (v) => typeof v === 'number' ? [v] : v, ease = (k) => k.ease || (k.pull ? 'launch' : defEase);
    K.forEach((k) => { if (!(ease(k) in EASE)) throw Error(`unknown ease "${k.ease}". Use: ${Object.keys(EASE).join(', ')}`); });
    const tan = K.map((k, i) => { const a = K[i - 1], b = K[i + 1];
      if (!a || !b || ease(k) !== 'flow' || ease(b) !== 'flow' || isCol(k.v) || typeof k.v === 'string') return null;
      return num(k.v).map((v, j) => { const s0 = (v - num(a.v)[j]) / (k.t - a.t || 1), s1 = (num(b.v)[j] - v) / (b.t - k.t || 1); if (s0 * s1 <= 0) return 0;
        const m = ((b.t - k.t) * s0 + (k.t - a.t) * s1) / (b.t - a.t); return Math.sign(m) * Math.min(Math.abs(m), 3 * Math.abs(s0), 3 * Math.abs(s1)); }); });
    return (t) => {
      if (t <= K[0].t) return K[0].v; const n = K.length - 1; if (t >= K[n].t) return K[n].v;
      let i = 1; while (t >= K[i].t) i++; const a = K[i - 1], b = K[i], d = b.t - a.t, p = cl((t - a.t) / d), e = ease(b);
      if (e === 'flow') { if (typeof a.v === 'string') return mix(a.v, b.v, EASE.soft(p));
        const p2 = p * p, p3 = p2 * p, out = num(a.v).map((v, j) => (2 * p3 - 3 * p2 + 1) * v + (p3 - 2 * p2 + p) * d * (tan[i - 1]?.[j] || 0) + (-2 * p3 + 3 * p2) * num(b.v)[j] + (p3 - p2) * d * (tan[i]?.[j] || 0));
        return typeof a.v === 'number' ? out[0] : out; }
      if (b.pull) { const w = b.wind ?? .36; return p < w ? mix(a.v, b.v, -b.pull * EASE.soft(p / w)) : mix(a.v, b.v, lerp(-b.pull, 1, EASE[e]((p - w) / (1 - w)))); }
      return mix(a.v, b.v, EASE[e](p));
    };
  }
  // how a loose part answers the thing it hangs from: a damped pendulum fed with the parent's recent past.
  function follow(f, { swing = 1.6, damp = .22, gain = 1, lag = 0 } = {}) {
    const w = 2 * Math.PI * swing, wd = w * Math.sqrt(1 - damp * damp), T = Math.min(4, 4.2 / (damp * w)), N = 72, h = []; let s = 0;
    for (let i = 0; i < N; i++) { const x = (i + .5) / N * T, y = Math.exp(-damp * w * x) * Math.sin(wd * x); h.push([x, y]); s += y; }
    return (t) => { const now = f(t), n = Array.isArray(now) ? now.length : 0, acc = n ? new Array(n).fill(0) : [0];
      for (const [x, y] of h) { const v = f(t - lag - x); for (let j = 0; j < acc.length; j++) acc[j] += (n ? v[j] : v) * y / s; }
      return n ? acc.map((a, j) => (a - now[j]) * gain) : (acc[0] - now) * gain; };     // 0 at rest; trails behind, swings past, settles
  }
  const AIRY = ['air', 'whoosh', 'whoosh-big', 'flutter', 'slide', 'paper'];
  // peak-speed moment of one segment
  function peakOf(f, a, b) { let best = 0, at = b; for (let i = 0; i < 80; i++) { const p = a + (b - a) * i / 80, q = a + (b - a) * (i + 1) / 80, d = dist(f(p), f(Math.min(q, b - 1e-6))); if (d > best * 1.0001) { best = d; at = (p + q) / 2; } } return at; }

  function compile(spec) {
    const dur = spec.seconds, fps = spec.fps || 30, size = spec.size || [1080, 1920], fns = {}, segs = [], cues = [];
    if (!(dur > 0)) throw Error('film needs `seconds`');
    const addCue = (t, s, o, src) => cues.push({ t: Math.round(cl(t, 0, dur - .02) * 1000) / 1000, s, db: o.db, pitch: o.pitch, len: o.len, pan: o.pan, src });
    const readTrack = (name, keys, kind, def) => {
      if (!Array.isArray(keys) || !keys.length || keys.some((k) => typeof k.t !== 'number' || k.v === undefined)) throw Error(`${kind} "${name}" must be a list of {t, v, ...} keys`);
      const f = track(keys, def); fns[name] = f;
      const span = Math.max(...keys.map((k) => dist(k.v, keys[0].v)), 1e-9);
      for (let i = 1; i < keys.length; i++) { const a = keys[i - 1], b = keys[i], d = dist(a.v, b.v); if (d < span * 1e-4) { if (b.sound) addCue(b.t, b.sound, b, name); continue; }
        const e = b.ease || (b.pull ? 'launch' : def), w = b.pull ? (b.wind ?? .36) * (b.t - a.t) : 0, peak = e === 'hold' ? b.t : peakOf(f, a.t + w, b.t);
        const seg = { name, kind, a: a.t, b: b.t, peak, ease: e, pull: b.pull || 0, quiet: b.quiet, why: b.why, big: d / span }; segs.push(seg);
        if (b.sound) { const at = b.at ?? (AIRY.includes(b.sound) ? 'peak' : 'land'); seg.cue = typeof at === 'number' ? at : at === 'start' ? a.t : at === 'peak' ? peak : b.t; addCue(seg.cue, b.sound, b, name); } }
    };
    for (const [n, k] of Object.entries(spec.moves || {})) readTrack(n, k, 'move', 'io');
    for (const [n, k] of Object.entries(spec.light || {})) readTrack('light.' + n, k, 'light', 'soft');
    const follows = Object.entries(spec.follows || {}).map(([n, o]) => { if (!fns[o.of]) throw Error(`follows "${n}": no move called "${o.of}"`); fns[n] = follow(fns[o.of], o); return n; });
    // camera: every key may set any of from, wide, pos, look, fov, zoom, roll; each is its own track
    const cam = {}, ck = (spec.camera || []); for (const c of ['pos', 'from', 'wide', 'look', 'fov', 'zoom', 'roll']) { const ks = ck.filter((k) => k[c] !== undefined && typeof k[c] !== 'string').map((k) => ({ t: k.t, v: k[c], ease: k.ease })); if (ks.length) cam[c] = track(ks, 'flow'); }
    const lookMarks = ck.filter((k) => typeof k.look === 'string').map((k) => ({ t: k.t, v: k.look })); if (lookMarks.length) { if (cam.look) throw Error('camera `look`: use either mark names or points in one film, not both'); cam.lookMarks = lookMarks; }
    for (let i = 1; i < ck.length; i++) if (ck[i].sound) addCue(ck[i].at === 'land' ? ck[i].t : (ck[i - 1].t + ck[i].t) / 2, ck[i].sound, ck[i], 'camera');
    const focus = (spec.focus || []).slice().sort((a, b) => a.t - b.t);
    const words = (spec.words || []).map((w) => ({ out: dur + 1, size: 84, y: .14, ...w })); words.forEach((w) => { if (w.out > dur - .4) w.out = dur + 1; if (w.sound) addCue(w.t + .08, w.sound, w, 'words'); });
    const S = spec.sound || {}; (S.cues || []).forEach((c) => addCue(c.t, c.s, c, c.for || 'cue'));
    cues.sort((a, b) => a.t - b.t);
    const at = (t) => { const m = { t }; for (const n in fns) m[n] = fns[n](t); return m; };
    // which mark has the focus, and how far along a hand-over we are (0.5 s, eased)
    const who = (list, t, key) => { let i = 0; while (i < list.length - 1 && t >= list[i + 1].t) i++; const c = list[i]; if (!c) return null; const k = i ? EASE.soft(cl((t - c.t) / (c.over ?? .6))) : 1; return { on: c[key], from: i ? list[i - 1][key] : c[key], k }; };
    return { spec, dur, fps, size, fns, segs, cues, follows, cam, camKeys: ck, focus, words, bed: S.bed, hush: S.hush || [], at, who, N: Math.round(dur * fps) };
  }
  G.MOTION = { EASE, track, follow, compile, mix, dist, cl, lerp, hex, AIRY };
})(typeof window !== 'undefined' ? window : globalThis);
