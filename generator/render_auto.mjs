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
  if (!process.argv.includes('--no-music')) {
    const M = renderMusic(tl.theme, DUR, SR);
    for (let i = 0; i < N; i++) L[i] += M[i];
  }
  for (const sc of tl.scenes.slice(1)) { // soft swoosh into each cut
    const st = Math.floor((sc.start - 0.3) * SR), len = Math.floor(0.42 * SR); let lp = 0;
    for (let k = 0; k < len; k++) {
      const i = st + k; if (i < 0 || i >= N) continue;
      const x = k / len; lp += (rnd() - lp) * (0.02 + 0.12 * x);
      L[i] += lp * Math.pow(Math.sin(Math.PI * x), 2) * 0.35;
    }
  }
  if (tl.scenes[1]) { // low boom on the first cut after the hook
    const bs = Math.floor(tl.scenes[1].start * SR);
    for (let k = 0; k < 1.2 * SR && bs + k < N; k++) {
      const x = k / SR; L[bs + k] += Math.sin(2 * Math.PI * (38 + 50 * Math.exp(-x * 6)) * x) * Math.exp(-x * 2.5) * 0.3;
    }
  }
  // pop/click auf jede Szene + Tick pro Untertitel-Gruppe (UI-Gefühl wie im Beispielvideo)
  const pop = (t0, f0, g) => { const a = Math.floor(t0 * SR); for (let k = 0; k < 0.12 * SR && a + k < N; k++) { const x = k / SR; if (a + k >= 0) L[a + k] += Math.sin(2 * Math.PI * (f0 + 500 * Math.exp(-x * 40)) * x) * Math.exp(-x * 35) * g; } };
  for (const sc of tl.scenes.slice(1)) pop(sc.start + 0.02, 330, 0.28);
  for (const c of (tl.captions || [])) if (c[0]) pop(c[0].s, 900, 0.07);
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
await page.goto(pathToFileURL(path.join(DIR, 'engine.html')).href);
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
  '[2:a]aformat=channel_layouts=stereo[m0];[v]asplit[v1][v2];[m0][v2]sidechaincompress=threshold=0.02:ratio=6:attack=15:release=250[m];[v1][m]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5[a]',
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
