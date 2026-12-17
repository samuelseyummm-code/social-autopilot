#!/usr/bin/env node
// direct.mjs: film.js → film.html (plays anywhere) → checks → film.mp4 with sound. No npm packages.
//   node direct.mjs doctor                what this computer has
//   node direct.mjs pack   film.js        film.html only (needs Node)
//   node direct.mjs check  film.js        the director's checks + check/sheet.jpg  (+ Chrome)
//   node direct.mjs stills film.js 1.2,3  full-size frames into check/             (+ Chrome)
//   node direct.mjs render film.js        film.mp4                                 (+ Chrome + ffmpeg)
//   node direct.mjs all    film.js        everything; renders only if the checks pass (--force to render anyway)
// Options: --scale 0.5 (quick draft)  --blur 8 (motion-blur samples, 1 = off)  --out name.mp4
import fs from 'node:fs'; import path from 'node:path'; import vm from 'node:vm'; import os from 'node:os';
import { spawn, spawnSync } from 'node:child_process'; import { fileURLToPath, pathToFileURL } from 'node:url';
const LIB = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'lib'), [cmd = 'doctor', file, ...rest] = process.argv.slice(2);
const opt = (n, d) => { const i = rest.indexOf('--' + n); return i < 0 ? d : rest[i + 1] && !rest[i + 1].startsWith('--') ? rest[i + 1] : true; };
const read = (f) => fs.readFileSync(path.join(LIB, f), 'utf8'); for (const f of ['motion.js', 'sound.js']) vm.runInThisContext(read(f), { filename: f });
const die = (m) => { console.error('STOP  ' + m); process.exit(1); };

// ---------- what is installed
function findChrome() { if (process.env.CHROME) return fs.existsSync(process.env.CHROME) ? process.env.CHROME : null; const h = os.homedir(), la = process.env.LOCALAPPDATA || '', pf = [process.env.PROGRAMFILES, process.env['PROGRAMFILES(X86)'], la].filter(Boolean);
  const c = process.platform === 'darwin' ? ['Google Chrome', 'Chromium', 'Microsoft Edge', 'Brave Browser'].flatMap((n) => [`/Applications/${n}.app/Contents/MacOS/${n}`, `${h}/Applications/${n}.app/Contents/MacOS/${n}`]) : process.platform === 'win32' ? pf.flatMap((p) => [`${p}\\Google\\Chrome\\Application\\chrome.exe`, `${p}\\Microsoft\\Edge\\Application\\msedge.exe`]) : [];
  for (const p of c) if (fs.existsSync(p)) return p; if (process.platform !== 'win32') for (const n of ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'microsoft-edge']) { const r = spawnSync('which', [n]); if (r.status === 0) return r.stdout.toString().trim(); }
  return null; }
const ffmpeg = process.env.FFMPEG || 'ffmpeg', hasFF = () => spawnSync(ffmpeg, ['-version']).status === 0;
if (cmd === 'doctor') { const c = findChrome(), f = hasFF(); console.log(`Node    ${process.version}\nChrome  ${c || 'NOT FOUND (no checks on the picture, no video; film.html still plays)'}\nffmpeg  ${f ? 'found' : 'NOT FOUND (no mp4; film.html still plays with sound). Mac: brew install ffmpeg. Windows: winget install ffmpeg'}`); process.exit(0); }
if (!file || !fs.existsSync(file)) die('give me a film.js'); const src = fs.readFileSync(file, 'utf8'), dir = path.dirname(path.resolve(file)), base = path.join(dir, path.basename(file, '.js'));

// ---------- load the direction sheet from film.js (the tracks are plain data, so Node can read them without a screen)
let F; { let spec; globalThis.film = (s) => { spec = s; }; try { vm.runInThisContext(src, { filename: path.basename(file) }); if (!spec) die('film.js never called film({...})'); F = MOTION.compile(spec); } catch (e) { die(`film.js: ${e.stack.split('\n').slice(0, 4).join('\n')}`); } }
const pack = () => { if (/<\/script/i.test(src)) die('film.js must not contain a closing script tag'); fs.writeFileSync(base + '.html', read('head.html') + ['three.js', 'motion.js', 'sound.js', 'stage.js', 'player.js'].map(read).join('') + read('mid.html') + src + read('tail.html')); console.log(`film    ${base}.html`); };

// ---------- checks that need no screen
const bad = [], warn = [], good = [], f2 = (t) => t.toFixed(2);
function sheetChecks() {
  const mv = F.segs.filter((s) => s.kind === 'move'), li = F.segs.filter((s) => s.kind === 'light'), say = (s) => `${s.name} ${f2(s.a)}-${f2(s.b)}s`;
  for (const [n, k] of [['movement', mv.length], ['light', li.length + Math.max(0, F.focus.length - 1)], ['camera', F.camKeys.length - 1], ['sound', F.cues.length]]) if (k < 1) bad.push(`TRACK  the ${n} track is empty. Nothing is directed until all four are.`);
  if (!F.focus.length) bad.push('FOCUS  no focus track. Say what the eye should be on from t=0.'); else if (F.focus[0].t > 0) bad.push('FOCUS  the focus track must start at t=0.');
  const lin = mv.concat(li).filter((s) => { if (s.why || s.b - s.a < .12 || s.ease === 'hold') return false; const f = F.fns[s.name], n = 24, v = []; for (let i = 0; i < n; i++) v.push(MOTION.dist(f(s.a + (s.b - s.a) * i / n), f(Math.min(s.b - 1e-6, s.a + (s.b - s.a) * (i + 1) / n)))); const m = v.reduce((a, b) => a + b) / n; return Math.sqrt(v.reduce((a, b) => a + (b - m) ** 2, 0) / n) / m < .08; });
  lin.length ? lin.forEach((s) => bad.push(`LINEAR ${say(s)} runs at one steady speed. Ease it, or add why:'...' if it is a machine.`)) : good.push(`${mv.length} moves, none at a steady speed`);
  // a big move that is over in three frames reads as a cut, not a move
  for (const s of mv) { if (s.why || s.quiet || s.ease === 'hold' || s.ease === 'snap' || s.big < .5 || s.b - s.a < .3) continue; const f = F.fns[s.name], tot = MOTION.dist(f(s.a), f(s.b)), w = 3 / F.fps; let m = 0; for (let t = s.a; t < s.b - w; t += .5 / F.fps) m = Math.max(m, MOTION.dist(f(t), f(Math.min(t + w, s.b - 1e-6))) / tot); if (m > .62) warn.push(`TOO QUICK ${say(s)} does ${Math.round(m * 100)}% of its travel in three frames, so nobody sees it. Give it longer, or a softer ease.`); }
  const wd = F.camKeys.map((k) => k.wide ?? (k.zoom ? 1 / k.zoom : null)).filter(Boolean); if (wd.length > 1 && Math.max(...wd) / Math.min(...wd) < 1.3 && !F.camKeys.some((k) => k.pos && F.spec.stage !== '2d')) warn.push('SAME SHOT the camera frames everything at nearly one size. Let the widest be at least 1.4 times the tightest, or change the angle clearly.');
  const pulls = mv.filter((s) => s.pull); pulls.length ? good.push(`${pulls.length} with a wind-up`) : bad.push('ANTICIPATION  nothing pulls back before it goes. Add pull:.12 to the main move.');
  F.follows.length ? good.push(`follow-through on ${F.follows.join(', ')}`) : bad.push('FOLLOW-THROUGH  no part keeps moving after the body stops. Add a `follows` entry and use it in draw.');
  const reads = (n) => { const q = n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); return new RegExp(`m\\[\\s*['"\`]${q}['"\`]|\\bm\\??\\.${q}\\b|\\bof:\\s*['"\`]${q}['"\`]`).test(src) || /\bm\[\s*[^'"\s]|\bm\[`|Object\.\w+\(m\)|\{[^}]*\}\s*=\s*m\b/.test(src); };
  for (const n of [...F.follows, ...new Set(mv.concat(li).map((s) => s.name))]) if (!n.match(/^light\.(key|fill|rim|exposure|backdrop|color|from|angle)$/) && !reads(n)) warn.push(`UNUSED ${n} is on the sheet but draw() never seems to read it`);
  const C = F.cues, near = (a, b) => C.some((c) => c.t >= a && c.t <= b); let silent = 0;
  for (const s of mv) { if (s.quiet) continue; if (s.ease === 'fall' && !near(s.b - .07, s.b + .07)) { silent++; bad.push(`SILENT HIT  ${say(s)} lands at ${f2(s.b)}s with no sound on it.`); } else if (!near(s.a - .05, s.b + .12)) { silent++; bad.push(`SILENT MOVE ${say(s)}. Put sound:'...' on the key, or quiet:'reason'.`); } }
  if (!silent) good.push(`${C.length} sounds, every move has one`);
  const ev = [...F.segs.flatMap((s) => [s.a, s.peak, s.b]), ...F.camKeys.map((k) => k.t), ...F.camKeys.slice(1).map((k, i) => (k.t + F.camKeys[i].t) / 2), ...F.focus.map((f) => f.t), ...F.words.map((w) => w.t + .08)]; C.filter((c) => c.src === 'cue' && !ev.some((t) => Math.abs(t - c.t) < .13)).forEach((c) => warn.push(`LOOSE SOUND ${c.s} at ${f2(c.t)}s sits on nothing that moves. Say what it belongs to with for:'...' or move it.`));
  for (let i = 1; i < C.length; i++) if (C[i].t - C[i - 1].t < .07 && C[i].s === C[i - 1].s) warn.push(`DOUBLE HIT ${C[i].s} twice at ${f2(C[i].t)}s. Keep one.`); if (C.length / F.dur > 4) warn.push(`BUSY SOUND ${(C.length / F.dur).toFixed(1)} sounds a second. Keep the ones that matter.`);
  let last = 0; const act = F.segs.map((s) => [s.a, s.b]).concat(F.camKeys.slice(1).map((k, i) => [F.camKeys[i].t, k.t])).sort((a, b) => a[0] - b[0]); for (const [a, b] of act.concat([[F.dur, F.dur]])) { if (a - last > 1.6) bad.push(`DEAD AIR nothing changes from ${f2(last)} to ${f2(a)}s`); last = Math.max(last, b); }
  const st = {}; mv.filter((s) => s.ease !== 'hold').forEach((s) => (st[f2(s.a)] ??= new Set()).add(s.name.split(/[._]/)[0])); for (const [t, n] of Object.entries(st)) if (n.size > 3) warn.push(`ALL AT ONCE ${n.size} things start at exactly ${t}s. Stagger them by 0.05 to 0.15 s.`);
  for (const [re, w] of [[/Math\.random/, 'Math.random (use D.rnd(n))'], [/Date\.now|performance\.now|new Date/, 'the clock'], [/requestAnimationFrame|setTimeout|setInterval/, 'a timer'], [/https?:\/\//, 'something from the internet']]) if (re.test(src.replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, (c) => /https?:\/\/[^\s]+\.(js|png|jpg|mp3|wav|css|woff)/.test(c) ? c : ''))) bad.push(`NOT REPEATABLE  film.js uses ${w}. Every frame must come from t alone.`);
  (src.match(/\b(?:position|rotation|scale)\.(?:[xyz]|set\()[^;\n]*/g) || []).filter((l) => /(?<![\w.])t\s*\*\s*[\d.]+|[\d.]+\s*\*\s*t(?![\w.])/.test(l) && !/sin|cos|wander/.test(l)).forEach((l) => bad.push(`LINEAR "${l.trim().slice(0, 70)}" moves straight off t. Put it on the sheet as a move.`));
}

// ---------- Chrome, spoken to directly over a pipe
async function chrome(scale) {
  const bin = findChrome(); if (!bin) return null; const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'director-')), gl = process.platform === 'darwin' ? ['--use-angle=metal'] : [];
  const p = spawn(bin, ['--headless=new', '--remote-debugging-pipe', `--user-data-dir=${tmp}`, '--no-first-run', '--no-default-browser-check', '--hide-scrollbars', '--mute-audio', '--force-color-profile=srgb', '--enable-gpu', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader', '--allow-file-access-from-files', '--window-size=900,900', ...gl, ...(process.getuid?.() === 0 ? ['--no-sandbox'] : []), 'about:blank'], { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] });
  let id = 0, left = ''; const wait = new Map(), errs = []; const dead = new Promise((_, no) => { p.on('exit', (c) => no(Error('Chrome closed by itself, code ' + c))); p.on('error', no); }); dead.catch(() => {});
  p.stdio[4].setEncoding('utf8').on('data', (d) => { left += d; let i; while ((i = left.indexOf('\0')) >= 0) { const m = JSON.parse(left.slice(0, i)); left = left.slice(i + 1); if (m.id) { const w = wait.get(m.id); wait.delete(m.id); m.error ? w[1](Error(m.error.message)) : w[0](m.result); } else if (m.method === 'Runtime.exceptionThrown') errs.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); else if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') errs.push(m.params.args.map((a) => a.value || a.description).join(' ')); } });
  const send = (method, params = {}, sessionId) => Promise.race([dead, new Promise((ok, no) => { wait.set(++id, [ok, no]); p.stdio[3].write(JSON.stringify({ id, method, params, sessionId }) + '\0'); })]);
  const close = async () => { try { await Promise.race([send('Browser.close'), new Promise((r) => setTimeout(r, 1500))]); } catch {} p.kill('SIGKILL'); try { fs.rmSync(tmp, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch {} };
  const { targetId } = await send('Target.createTarget', { url: 'about:blank' }), { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true }); await send('Runtime.enable', {}, sessionId); await send('Page.enable', {}, sessionId);
  await send('Page.navigate', { url: pathToFileURL(base + '.html').href + `?tool&scale=${scale}` }, sessionId);
  const ev = async (e) => { const r = await send('Runtime.evaluate', { expression: e, awaitPromise: true, returnByValue: true }, sessionId); if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
  const t0 = Date.now(); while (!(await ev('!!(window.DIRECTOR&&DIRECTOR.ready)||!!window.FILM_ERROR'))) { if (Date.now() - t0 > 180000) { await close(); die('the film did not open within 3 minutes'); } await new Promise((r) => setTimeout(r, 150)); }
  const err = await ev('window.FILM_ERROR||""'); if (err) { await close(); die('the film crashed in the browser:\n' + err.split('\n').slice(0, 6).join('\n')); } return { ev, close, errs };
}

// ---------- checks that look at the picture
async function pictureChecks() {
  const c = await chrome(.5); if (!c) { warn.push('PICTURE NOT CHECKED  Chrome was not found, so light, focus and framing were not looked at.'); return; }
  const out = path.join(dir, 'check'); fs.mkdirSync(out, { recursive: true });
  try {
    const n = 16, ts = [...Array(n)].map((_, i) => +(i * (F.dur - .05) / (n - 1)).toFixed(2)); fs.writeFileSync(path.join(out, 'sheet.jpg'), Buffer.from(await c.ev(`DIRECTOR.sheet(${JSON.stringify(ts)},${F.size[0] > F.size[1] ? 4 : 8},${F.size[0] > F.size[1] ? 460 : 270})`), 'base64')); console.log(`look    ${path.join(out, 'sheet.jpg')}`);
    const h = F.dur * .61, a = await c.ev(`DIRECTOR.hash(${h})`); await c.ev('DIRECTOR.hash(0.1)'); if (a !== await c.ev(`DIRECTOR.hash(${h})`)) bad.push('NOT REPEATABLE  the same second drew two different pictures. draw() is keeping state between frames.'); else good.push('every frame is a pure function of time');
    const P = []; for (const t of ts) P.push(await c.ev(`DIRECTOR.probe(${t})`)); fs.writeFileSync(path.join(out, 'light.json'), JSON.stringify(P, (k, v) => k === 'map' ? undefined : v, 1)); const asp = F.size[1] / F.size[0];
    const at = (l) => l.map((p) => f2(p.t)).join(', '), blank = P.filter((p) => p.sd < .012 || p.p995 < .06), P2 = P.filter((p) => !blank.includes(p)); if (blank.length) bad.push(`BLANK  nothing to see at ${at(blank)}s`); if (blank.some((p) => p.t === 0)) bad.push('BLANK  the first frame is empty. Open on the hero, already lit.');
    let run = 0; for (let i = 1; i < P.length; i++) { const d = P[i].map.reduce((s, v, k) => s + Math.abs(v - P[i - 1].map[k]), 0) / P[i].map.length; run = d < .012 ? run + ts[i] - ts[i - 1] : 0; if (run > F.dur * .34) { warn.push(`NOTHING NEW  the picture hardly changes for ${run.toFixed(1)}s up to ${f2(ts[i])}s. Bring the camera in, move the light, or cut the film shorter.`); break; } }
    const off = P2.filter((p) => p.focus[0] < .04 || p.focus[0] > .96 || p.focus[1] < .04 || p.focus[1] > .96); if (off.length) bad.push(`FOCUS LOST  what you told the eye to look at is out of frame at ${at(off)}s`);
    const noF = P2.filter((p) => !off.includes(p) && (p.near < p.p96 * .72 || p.inner < p.outer * 1.35)); noF.length > 1 ? bad.push(`NO FOCAL POINT  at ${at(noF)}s the focus is not the brightest area. Dim what is around it (look.edge, look.fillP, light.backdrop, a darker floor) or lift the key.`) : good.push('one bright focal point all the way through');
    const pullAway = P2.filter((p) => !noF.includes(p) && !off.includes(p) && Math.hypot(p.brightest[0] - p.focus[0], (p.brightest[1] - p.focus[1]) * asp) > .36); if (pullAway.length) warn.push(`EYE PULLED AWAY  the brightest area is far from the focus at ${at(pullAway)}s (brightest spots are in check/light.json)`);
    const dark = P2.filter((p) => p.p995 < .42); if (dark.length > n * .3) bad.push(`TOO DARK  for a phone at ${at(dark)}s. Raise lens.exposure or the key.`); const hot = P2.filter((p) => p.clip > .035); if (hot.length) bad.push(`BURNT OUT  more than 3% pure white at ${at(hot)}s. Lower the glow or the key.`);
    const small = P2.filter((p) => p.boxes[p.on] && Math.max(p.boxes[p.on][2], p.boxes[p.on][3] * .8) < .20); if (small.length > n * .5) bad.push(`TINY HERO  the thing in focus fills under a fifth of the frame for most of the film. Move the camera in.`);
    const cut = P2.filter((p) => { const b = p.boxes[p.on]; return b && (b[0] < -.04 || b[0] + b[2] > 1.04) && b[2] > .05; }); if (cut.length > n * .25) warn.push(`CROPPED  the hero runs off the side at ${at(cut)}s. Fine if you meant it.`);
    for (const w of F.words) { const b = await c.ev(`DIRECTOR.words(${Math.min(F.dur - .05, (w.t + Math.min(w.out, F.dur)) / 2)})`); if (b.some((q) => q[0] < F.size[0] * .07 || q[0] + q[2] > F.size[0] * .93 || q[1] < F.size[1] * .06 || q[1] + q[3] > F.size[1] * .86)) warn.push(`WORDS  "${String(w.text).replace(/\n/g, ' ').slice(0, 28)}" sit too near the edge for a phone app`); if (Math.min(w.out, F.dur) - w.t < .7 + String(w.text).split(/\s+/).length * .22) warn.push(`WORDS  "${String(w.text).replace(/\n/g, ' ').slice(0, 28)}" leave before most people can read them`); }
    if (c.errs.length) bad.push('BROWSER ERROR  ' + c.errs[0].split('\n').slice(0, 3).join(' '));
  } finally { await c.close(); }
}
const report = () => { good.forEach((g) => console.log('ok      ' + g)); warn.forEach((g) => console.log('maybe   ' + g)); bad.forEach((g) => console.log('FIX     ' + g)); console.log(bad.length ? `\n${bad.length} to fix.` : warn.some((w) => w.startsWith('PICTURE')) ? '\nThe sheet passes. The picture itself was not checked.' : '\nChecks passed. Now look at check/sheet.jpg yourself: the checks cannot see whether it is beautiful.'); };

// ---------- the video
async function render() {
  const scale = Number(opt('scale', 1)), blur = Number(opt('blur', 8)), out = path.resolve(dir, String(opt('out', path.basename(base) + '.mp4'))), m = SOUND.mix(F.cues, { dur: F.dur, bed: F.bed, hush: F.hush }), wav = base + '.wav'; fs.writeFileSync(wav, SOUND.wav(m)); console.log(`sound   ${wav}  (${m.rows.length} sounds, ${m.lufs.toFixed(1)} LUFS)`);
  if (!hasFF()) { console.log('SKIPPED the mp4: ffmpeg is not installed. film.html plays the whole thing with sound.'); return; } const c = await chrome(scale); if (!c) { console.log('SKIPPED the mp4: Chrome is not installed. film.html plays in any browser.'); return; }
  const ff = spawn(ffmpeg, ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(F.fps), '-c:v', 'mjpeg', '-i', '-', '-i', wav, '-map', '0:v', '-map', '1:a', '-vf', 'scale=in_range=pc:in_color_matrix=bt601:out_range=tv:out_color_matrix=bt709,format=yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-maxrate', '22M', '-bufsize', '44M', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] });
  const done = new Promise((r) => ff.on('close', r)), S = [], t0 = Date.now(); ff.stdin.on('error', () => {});
  try { for (let i = 0; i < F.N; i++) { const r = await c.ev(`DIRECTOR.jpeg(${(i / F.fps).toFixed(5)},${blur})`); S.push(r.s); if (!ff.stdin.write(Buffer.from(r.j, 'base64'))) await new Promise((r) => ff.stdin.once('drain', r)); if (i && i % 60 === 0) console.log(`frame   ${i}/${F.N}  ${((Date.now() - t0) / i / 1000).toFixed(2)} s each`); } } finally { ff.stdin.end(); await c.close(); }
  if (await done) die('ffmpeg could not write the video'); const d = (a, b) => S[a].reduce((s, v, i) => s + Math.abs(v - S[b][i]), 0) / 48, flash = []; for (let i = 1; i < S.length - 1; i++) { const n = Math.min(d(i - 1, i), d(i, i + 1)); if (n > .012 && d(i - 1, i + 1) < .45 * n) flash.push(f2(i / F.fps)); }
  console.log(`${flash.length ? 'FIX     single-frame flash at ' + flash.join(', ') + 's' : 'ok      no blank or flashing frames in ' + S.length}`); console.log(`video   ${out}  ${F.dur}s, ${((Date.now() - t0) / 1000).toFixed(0)}s to render`); if (flash.length) process.exitCode = 1;
}

if (cmd === 'pack') pack();
else if (cmd === 'check') { pack(); sheetChecks(); await pictureChecks(); report(); if (bad.length) process.exitCode = 1; }
else if (cmd === 'stills') { pack(); const c = await chrome(1) || die('Chrome not found'); const ts = String(rest[0] || '0').split(',').map(Number), out = path.join(dir, 'check'); fs.mkdirSync(out, { recursive: true }); for (const t of ts) { const r = await c.ev(`DIRECTOR.jpeg(${t},8)`), f = path.join(out, `still-${f2(t)}.jpg`); fs.writeFileSync(f, Buffer.from(r.j, 'base64')); console.log(f); } await c.close(); }
else if (cmd === 'render') { pack(); await render(); }
else if (cmd === 'all') { pack(); sheetChecks(); await pictureChecks(); report(); if (bad.length && !opt('force')) { console.log('Not rendering until these are fixed.'); process.exitCode = 1; } else await render(); }
else die('unknown command ' + cmd);
