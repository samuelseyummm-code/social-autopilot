// Eigene, lizenzfreie Hintergrundmusik (im Code erzeugt) – je Bereich ein anderer Stil.
// gym = Trap/Phonk-Beat, lifehack = lockerer Tanz-Beat, glaube = ruhiger Pad-Teppich.
const mtof = m => 440 * Math.pow(2, (m - 69) / 12);
const MAJ = [0, 4, 7], MIN = [0, 3, 7];

const STYLE = {
  gym: { bpm: 140, prog: [[57, MIN], [53, MAJ], [48, MAJ], [55, MAJ]], bass: [33, 29, 24, 31], vol: 0.9 },
  lifehack: { bpm: 118, prog: [[60, MAJ], [55, MAJ], [57, MIN], [53, MAJ]], bass: [36, 31, 33, 29], vol: 0.8 },
  glaube: { bpm: 72, prog: [[60, MAJ], [55, MAJ], [57, MIN], [53, MAJ]], bass: [36, 31, 33, 29], vol: 0.7 },
};

import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const MUSIC_DIR = path.join(path.dirname(fileURLToPath(import.meta.url)), 'music');

// Echter Track aus music/<bereich>/ (lizenziert, siehe music/LIZENZEN.md); sonst Eigenbau-Beat.
export function renderMusic(niche, dur, SR, track) {
  try {
    const dir = path.join(MUSIC_DIR, niche);
    const files = fs.existsSync(dir) ? fs.readdirSync(dir).filter(f => /\.(mp3|wav|m4a|ogg)$/i.test(f)) : [];
    if (files.length) {
      // fester Track aus timeline.json (vom Skript passend gewählt); sonst Standard aus tracks.json – nie zufällig
      let pick = track && files.includes(track) ? track : null;
      if (!pick) { try { const T = JSON.parse(fs.readFileSync(path.join(MUSIC_DIR, 'tracks.json'), 'utf8'))[niche] || []; pick = (T.find(t => t.default) || T[0] || {}).file; } catch {} }
      if (!pick || !files.includes(pick)) pick = files.sort()[0];
      console.log('Musik:', niche + '/' + pick);
      const buf = execFileSync('ffmpeg', ['-v', 'error', '-i', path.join(dir, pick),
        '-af', 'silenceremove=start_periods=1:start_threshold=-45dB', '-ac', '1', '-ar', String(SR), '-f', 'f32le', '-'], { maxBuffer: 1 << 30 });
      const src = new Float32Array(buf.buffer, buf.byteOffset, Math.floor(buf.length / 4));
      const N = Math.ceil(dur * SR), L = new Float32Array(N), xf = Math.floor(0.5 * SR);
      if (src.length > xf * 4) {
        // laengere Tracks: nicht immer ab Sekunde 0, sondern ab einem zufaelligen Punkt im ersten Drittel
        let pos = 0; // immer ab dem Anfang des Tracks
        for (let i = 0; i < N; i++) {
          if (pos >= src.length) pos = 0; // zu kurz -> nahtlos wiederholen
          L[i] = src[pos++];
        }
        let sq = 0; for (let i = 0; i < N; i++) sq += L[i] * L[i];
        const rms = Math.sqrt(sq / N) || 1, g = 0.16 / rms; // gleiche Lautstaerke fuer alle Tracks
        for (let i = 0; i < N; i++) L[i] = Math.max(-0.95, Math.min(0.95, L[i] * g));
        for (let i = 0; i < xf && i < N; i++) L[i] *= i / xf; // weicher Einstieg
        return L;
      }
    }
  } catch (e) { console.log('Musik-Datei fehlgeschlagen, nutze Eigenbau:', e.message); }
  return renderSynth(niche, dur, SR);
}

function renderSynth(niche, dur, SR) {
  const S = STYLE[niche] || STYLE.lifehack;
  const N = Math.ceil(dur * SR), L = new Float32Array(N);
  let seed = 7; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647) * 2 - 1;
  const step = 60 / S.bpm / 4; // 16tel
  const add = (t0, len, fn, g) => {
    const a = Math.max(0, Math.floor(t0 * SR)), b = Math.min(N, Math.floor((t0 + len) * SR));
    for (let i = a; i < b; i++) L[i] += fn((i - a) / SR, (i - a) / (b - a)) * g;
  };
  const kick = (t, g) => add(t, 0.28, (x) => Math.sin(2 * Math.PI * (48 * x + 90 * (1 - Math.exp(-x * 28)) / 28)) * Math.exp(-x * 11), g);
  const clap = (t, g) => add(t, 0.16, (x) => rnd() * Math.exp(-x * 28) * (x < 0.012 ? 0.4 : 1), g);
  let hp = 0;
  const hat = (t, g, len = 0.045) => add(t, len, (x) => { const n = rnd(); const o = n - hp; hp = n; return o * Math.exp(-x * (3 / len)); }, g);
  const bass = (t, len, m, g) => add(t, len, (x, p) => Math.tanh(2.2 * Math.sin(2 * Math.PI * mtof(m) * x)) * Math.exp(-x * 2.2) * Math.min(1, x * 200) * (1 - p * 0.2), g);
  const pluck = (t, m, g, len = 0.35) => add(t, len, (x) => (Math.sin(2 * Math.PI * mtof(m) * x) + 0.4 * Math.sin(4 * Math.PI * mtof(m) * x)) * Math.exp(-x * 9), g);
  const pad = (t, len, notes, g) => add(t, len, (x, p) => {
    let s = 0; for (const m of notes) for (const d of [-0.004, 0.004]) { const f = mtof(m) * (1 + d); s += Math.sin(2 * Math.PI * f * x) + 0.3 * Math.sin(4 * Math.PI * f * x); }
    return s * Math.min(1, x / 0.5) * Math.min(1, (1 - p) * 6);
  }, g);

  const bars = Math.ceil(dur / (step * 16)) + 1;
  for (let bar = 0; bar < bars; bar++) {
    const [root, q] = S.prog[bar % 4], chord = q.map(i => root + i), bm = S.bass[bar % 4];
    const T = k => bar * 16 * step + k * step;
    if (niche === 'gym') {
      for (const k of [0, 6, 10, bar % 4 === 3 ? 13 : -1]) if (k >= 0) kick(T(k), 0.9);
      clap(T(8), 0.5);
      for (let k = 0; k < 16; k += 2) hat(T(k), 0.34);
      for (const k of [14, 15]) hat(T(k), 0.18, 0.03);
      for (const k of [0, 6, 10]) bass(T(k), step * 5, bm + 12, 0.3);
      [0, 3, 6, 10, 12].forEach((k, i) => pluck(T(k), chord[i % 3] + 12, 0.34));
    } else if (niche === 'lifehack') {
      for (const k of [0, 4, 8, 12]) kick(T(k), 0.8);
      for (const k of [4, 12]) clap(T(k), 0.4);
      for (const k of [2, 6, 10, 14]) hat(T(k), 0.36);
      for (const k of [2, 6, 10, 14]) bass(T(k), step * 2.5, bm + 12, 0.22);
      [0, 3, 6, 10, 11, 14].forEach((k, i) => pluck(T(k), chord[i % 3] + 12, 0.34, 0.25));
    } else {
      if (bar % 1 === 0) { kick(T(0), 0.35); kick(T(8), 0.25); }
      for (let k = 0; k < 16; k += 2) hat(T(k), 0.07, 0.05);
      pad(T(0), step * 16, chord.concat(chord[0] + 12), 0.05);
      bass(T(0), step * 16, bm, 0.3);
      for (let k = 0; k < 16; k += 2) pluck(T(k), chord[(k / 2) % 3] + 24, 0.09, 0.5);
    }
  }
  let peak = 0; for (let i = 0; i < N; i++) peak = Math.max(peak, Math.abs(L[i]));
  const norm = peak > 0 ? 0.5 * S.vol / peak : 1;
  for (let i = 0; i < N; i++) L[i] *= norm;
  return L;
}
