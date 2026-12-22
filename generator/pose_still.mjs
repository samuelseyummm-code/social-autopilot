// Testbilder einer Pose: node pose_still.mjs <auftrag.json> <ausgabe-ordner>
// auftrag.json: { poses: {name: {...}}, shots: [{ visual, t }] } -> <ordner>/0.jpg, 1.jpg …
import puppeteer from 'puppeteer-core';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const DIR = path.dirname(fileURLToPath(import.meta.url)), job = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')), out = process.argv[3];
const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--no-sandbox', '--allow-file-access-from-files'] });
try {
  const page = await browser.newPage();
  await page.goto(pathToFileURL(path.join(DIR, 'story.html')).href);
  for (const [i, s] of job.shots.entries()) {
    const url = await page.evaluate(async (d, t) => { await window.setData(d); window.draw(t); const c = document.createElement('canvas'); c.width = 540; c.height = 960; c.getContext('2d').drawImage(document.getElementById('c'), 0, 0, 540, 960); return c.toDataURL('image/jpeg', .9); },
      { poses: job.poses, payoff: 99, captions: [], scenes: [{ start: -1, end: 60, visual: s.visual }, { start: 60, end: 61, visual: s.visual }] }, s.t);
    fs.writeFileSync(path.join(out, `${i}.jpg`), Buffer.from(url.split(',')[1], 'base64'));
  }
} finally { await browser.close(); }
