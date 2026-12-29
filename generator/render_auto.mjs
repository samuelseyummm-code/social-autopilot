// Renders a job folder made by make_video.py (timeline.json + voice.wav) into video.mp4.
// Usage: node render_auto.mjs <jobDir> [--music] [--stills]
import puppeteer from 'puppeteer-core';
import { spawn, execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { renderMusic } from './music.mjs';

const DIR = path.dirname(fileURLToPath(import.meta.url));
const JOB = path.resolve(process.argv[2]);
const FPS = 30, SR = 48000;
const tl = JSON.parse(fs.readFileSync(path.join(JOB, 'timeline.json'), 'utf8'));
const voice = path.join(JOB, 'voice.wav');
const voiceDur = parseFloat(execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', voice]).toString());
// Loop: das Video endet direkt nach dem letzten Wort, ohne Nachlauf (Ende geht nahtlos in den Anfang über)
const DUR = Math.min(Math.max(voiceDur, tl.duration), tl.duration + 0.1);

// ---- sound effects (+ optional soft music bed) ----
function makeAudio() {
  const N = Math.ceil(DUR * SR), L = new Float32Array(N);
  let seed = 3; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647 - 0.5;
  // Director-Sound: jede sichtbare Bewegung hat ihren Ton, Treffer exakt auf dem Aufsetz-Frame,
  // Musik setzt kurz vor der Auflösung aus, die Auflösung ist der lauteste Moment.
  const scenes = tl.scenes, n = scenes.length;
  const PAY = Number.isInteger(tl.payoff) && tl.payoff > 0 && tl.payoff < n ? tl.payoff : Math.round(n * 0.66);
  const payT = scenes[PAY] ? scenes[PAY].start : null;
  if (!process.argv.includes('--no-music')) {
    const M = renderMusic(tl.theme, DUR, SR, tl.music);
    for (let i = 0; i < N; i++) {
      let g = 1;
      if (payT !== null) { // Musik raus 0,7 s vor der Auflösung, mit dem Schlag wieder rein
        const t = i / SR, a = payT - 0.7;
        if (t > a - 0.25 && t < payT) g = 1 - Math.min(1, (t - (a - 0.25)) / 0.25);
        else if (t >= payT && t < payT + 0.3) g = (t - payT) / 0.3;
      }
      L[i] += M[i] * g;
    }
  }
  const add = (t0, len, fn) => { const a = Math.floor(t0 * SR); for (let k = 0; k < len * SR; k++) { const i = a + k; if (i >= 0 && i < N) L[i] += fn(k / SR, k / (len * SR)); } };
  // Luft: Whoosh (gefiltertes Rauschen, schwillt an und ab)
  const whoosh = (t0, len, g) => { let lp = 0; add(t0, len, (x, q) => { lp += (rnd() - lp) * (0.03 + 0.25 * q); return lp * Math.pow(Math.sin(Math.PI * q), 2) * g; }); };
  // weicher Aufsetzer (Icon landet): tiefer Ton + kurzer Klick
  const thock = (t0, f, g) => add(t0, 0.25, x => (Math.sin(2 * Math.PI * (f + f * 1.5 * Math.exp(-x * 30)) * x) * Math.exp(-x * 22) + (x < 0.004 ? rnd() * 1.5 : 0)) * g);
  // Holz-Klick (Nummer, Schalter)
  const click = (t0, g) => add(t0, 0.06, x => Math.sin(2 * Math.PI * 1800 * x) * Math.exp(-x * 120) * g);
  // richtig: heller Zwei-Ton
  const ding = (t0, g) => add(t0, 0.7, x => (Math.sin(2 * Math.PI * 1047 * x) + 0.6 * Math.sin(2 * Math.PI * 1568 * x) * (x > 0.08)) * Math.exp(-x * 6) * g);
  // falsch: dumpfer Ton
  const dunk = (t0, g) => add(t0, 0.4, x => (Math.sin(2 * Math.PI * 110 * x) + 0.5 * Math.sin(2 * Math.PI * 104 * x)) * Math.exp(-x * 9) * g);
  // ruhiger Glockenton (Vers)
  const chime = (t0, g) => add(t0, 1.6, x => (Math.sin(2 * Math.PI * 784 * x) + 0.4 * Math.sin(2 * Math.PI * 1568 * x)) * Math.exp(-x * 2.5) * Math.min(1, x / 0.01) * g);
  // Steigen vor der Auflösung + großer Schlag
  const riser = (t1, len, g) => { let lp = 0; add(t1 - len, len, (x, q) => { lp += (rnd() - lp) * (0.02 + 0.5 * q * q); return lp * q * q * g; }); };
  const boom = (t0, g) => add(t0, 1.6, x => (Math.sin(2 * Math.PI * (40 + 70 * Math.exp(-x * 7)) * x) * Math.exp(-x * 2.2) + (x < 0.02 ? rnd() * (1 - x / 0.02) : 0)) * g);

  if (tl.style === 'story') {
    // Zeichentrick: Atmosphäre je Ort + Ton zu jeder sichtbaren Aktion
    const amb = (t0, t1, kind) => { let lp = 0, lp2 = 0; add(t0, t1 - t0, (x, q) => { const r = rnd(); lp += (r - lp) * (kind === 'rain' ? .55 : .03); lp2 += (lp - lp2) * .5;
      const fade = Math.min(1, x / .3, (t1 - t0 - x) / .3); return (kind === 'rain' ? (r - lp2) * .16 : lp * .5) * fade; }); };
    scenes.forEach((sc, i) => { const v = sc.visual || {}, d = sc.end - sc.start, ov = v.overlay || {};
      if (v.loc === 'street_night') amb(sc.start, sc.end, 'rain'); else if (v.loc === 'park') amb(sc.start, sc.end, 'wind');
      if (i > 0 && v.trans === 'whip') whoosh(sc.start - .1, .45, .5);
      // Treffer genau auf dem sichtbaren Einschlag
      if (v.ereignis === 'absturz') { whoosh(sc.start - .05, .45, .5); boom(sc.start + .42, .8); for (const [f, g] of [[523, .3], [817, .22], [1290, .16], [2110, .1]]) add(sc.start + .42, 1.1, x => Math.sin(2 * Math.PI * f * x) * Math.exp(-x * 5) * g); thock(sc.start + .77, 160, .35); }
      if (v.vergleich) { whoosh(sc.start, .3, .4); dunk(sc.start + .3, .35); whoosh(sc.start + .16, .3, .4); ding(sc.start + .62, .22); }
      if (v.ereignis === 'umfallen') { whoosh(sc.start + .15, .5, .5); boom(sc.start + .62, .6); thock(sc.start + .62, 90, .6); }
      if (v.ereignis === 'schmerz') { add(sc.start + .08, .5, x => (Math.sign(Math.sin(2 * Math.PI * (190 - 120 * x) * x)) * .5 + rnd()) * Math.exp(-x * 9) * .32); boom(sc.start + .08, .3); }
      if (v.licht === 'spannung' && scenes[i - 1]?.visual?.licht !== 'spannung') add(sc.start, Math.min(d, 2.4), (x, q) => { const y = x % .8; return Math.sin(2 * Math.PI * 52 * x) * (Math.exp(-y * 16) + .7 * Math.exp(-Math.abs(y - .22) * 30)) * .7; }); // Herzschlag
      if (ov.kind === 'countdown') for (let k = 0; k < 3; k++) { click(sc.start + d * k / 3, .6); thock(sc.start + d * k / 3, k === 2 ? 440 : 300, .35); }
      if (i === PAY) { riser(sc.start, 1.1, 0.5); boom(sc.start, 0.75); }
      if (['doc', 'phone', 'verse'].includes(ov.kind)) { whoosh(sc.start + .2, .45, .3); if (.85 < d) thock(sc.start + .8, 220, .2); }
      if (ov.kind === 'doc' && ov.stamp && d * .5 < d - .1) { boom(sc.start + d * .5, .35); thock(sc.start + d * .5, 120, .5); }
      if (ov.kind === 'bubble') click(sc.start + .22, .35);
      if (ov.kind === 'number') for (let k = .2; k < Math.min(1.1, d - .1); k += .08) click(sc.start + k, .1 + .1 * k);
      if (ov.kind === 'choice') { click(sc.start + .3, .4); click(sc.start + .5, .4); }
      if ((v.chars || []).some(c => c.expr === 'shock')) thock(sc.start + .1, 300, .18);
    });
  } else scenes.forEach((sc, i) => {
    const d = sc.end - sc.start, ty = sc.visual?.type, at = (o) => o < d - 0.05; // nur Töne, deren Bewegung noch sichtbar ist
    if (i === 0) return; // Bild 0 läuft schon (Loop)
    if (i === PAY) { riser(sc.start, 1.1, 0.5); boom(sc.start, 0.75); }
    if (ty === 'verse') { if (at(0.2)) chime(sc.start + 0.2, 0.22); return; }
    if (ty === 'compare') { if (at(0.35)) thock(sc.start + 0.35, 150, 0.3); if (at(0.7)) thock(sc.start + 0.7, 190, 0.3);
      if (at(0.6)) dunk(sc.start + 0.6, 0.25); if (at(1.05)) ding(sc.start + 1.05, 0.13); return; }
    if (ty === 'number') { for (let k = 0.1; k < Math.min(1.2, d - 0.1); k += 0.1) click(sc.start + k, 0.12 + 0.12 * k); return; }
    if (ty === 'step' && at(0.25)) click(sc.start + 0.25, 0.3);
    if (i !== PAY) whoosh(sc.start + 0.12, 0.55, 0.28);           // Icon holt Schwung und steigt auf
    if (at(0.75)) thock(sc.start + 0.75, 160, i === PAY ? 0.2 : 0.32); // Icon setzt auf (ICON_LAND)
    if (ty === 'dont' && at(1.0)) dunk(sc.start + 1.0, 0.3);       // Badge landet (BADGE_LAND)
    if (ty === 'do' && at(1.0)) ding(sc.start + 1.0, 0.14);
  });
  const pcm = Buffer.alloc(N * 2);
  for (let i = 0; i < N; i++) pcm.writeInt16LE(Math.max(-1, Math.min(1, L[i])) * 32767 | 0, i * 2);
  fs.writeFileSync(path.join(JOB, 'fx.raw'), pcm);
}

const browser = await puppeteer.launch({
  executablePath: process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  headless: true, args: ['--force-device-scale-factor=1', '--no-sandbox', '--allow-file-access-from-files'],
});
const page = await browser.newPage();
await page.setViewport({ width: 1080, height: 1920 });
await page.goto(pathToFileURL(path.join(DIR, tl.style === 'story' ? 'story.html' : 'engine.html')).href);
await page.evaluate(d => window.setData(d), tl);
const frame = t => page.evaluate(t => { window.draw(t); return document.getElementById('c').toDataURL('image/jpeg', 0.93); }, t)
  .then(u => Buffer.from(u.split(',')[1], 'base64'));

if (process.argv.includes('--stills')) { // one still per scene
  for (const [i, sc] of tl.scenes.entries())
    fs.writeFileSync(path.join(JOB, `still_${String(i).padStart(2, '0')}.jpg`), await frame(Math.min(sc.end - 0.05, sc.start + 0.9)));
  await browser.close(); process.exit(0);
}

makeAudio();
const out = path.join(JOB, 'video.mp4');
const ff = spawn('ffmpeg', ['-y', '-v', 'error',
  '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
  '-i', voice, '-f', 's16le', '-ar', String(SR), '-ac', '1', '-i', path.join(JOB, 'fx.raw'),
  '-filter_complex',
  '[1:a]aresample=48000,highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,volume=1.5,aformat=channel_layouts=stereo[v];' +
  '[2:a]aformat=channel_layouts=stereo,volume=0.15[m];[v][m]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=7[a]',
  '-map', '0:v', '-map', '[a]', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-preset', 'medium', '-crf', '19',
  '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', '-t', String(DUR), out], { stdio: ['pipe', 'inherit', 'inherit'] });

const total = Math.ceil(DUR * FPS);
for (let f = 0; f < total; f++) {
  const jpg = await frame(f / FPS);
  if (!ff.stdin.write(jpg)) await new Promise(r => ff.stdin.once('drain', r));
}
ff.stdin.end();
await new Promise(r => ff.on('close', r));
await browser.close();
fs.rmSync(path.join(JOB, 'fx.raw'));
console.error('video ->', out);
