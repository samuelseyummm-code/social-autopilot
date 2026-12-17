// The whale comes up for the moon. Flat shapes, layered like cut paper, lit from one side.
film({
  title: 'The whale and the moon', seconds: 8, stage: '2d', size: [1080, 1920],
  look: { light: 'pool', from: [1, 1.3, 1], key: '#ffe9c4', backdrop: '#123048', top: '#060d1c', accent: '#ffd48a', edge: .42, radius: .34 },

  moves: {
    'whale.up': [{ t: .5, v: 0 }, { t: 3.2, v: 1, ease: 'out', pull: .10, wind: .38, sound: 'whoosh-big', db: -2 }, { t: 4.75, v: -.55, ease: 'fall', sound: 'splash', db: 4 }],
    'whale.tilt': [{ t: 1.4, v: -.95 }, { t: 2.2, v: -1.05, ease: 'soft', quiet: 'under water' }, { t: 3.2, v: -.30, ease: 'soft', quiet: 'same move as whale.up' }, { t: 4.75, v: .85, ease: 'io', quiet: 'same move as whale.up' }],
    'ring': [{ t: 4.72, v: 0 }, { t: 7.2, v: 1, ease: 'out', quiet: 'the splash' }],
    'swell': [{ t: 4.75, v: 0 }, { t: 5.1, v: 1, ease: 'out', quiet: 'the splash' }, { t: 7.4, v: 0, ease: 'settle', quiet: 'the splash' }],
  },
  follows: { tail: { of: 'whale.tilt', swing: .9, damp: .30, gain: .9 }, fin: { of: 'whale.up', swing: 1.2, damp: .22, gain: 1.1 } },
  light: { moon: [{ t: 0, v: .75 }, { t: 3.1, v: 1.15 }, { t: 5.2, v: .9 }], exposure: [{ t: 0, v: .92 }, { t: 3, v: 1.06 }, { t: 6, v: 1 }] },
  focus: [{ t: 0, on: 'moon' }, { t: 2.1, on: 'whale', over: .7 }, { t: 4.0, on: 'moon', over: .7 }],
  camera: [{ t: 0, pos: [540, 900], zoom: 1 }, { t: 2.0, pos: [540, 980], zoom: 1.14 }, { t: 3.3, pos: [560, 830], zoom: 1.36 }, { t: 5.2, pos: [540, 930], zoom: 1.14 }, { t: 8, pos: [540, 900], zoom: 1, ease: 'soft' }],
  sound: { bed: 'wonder', cues: [{ t: 2.18, s: 'splash', db: -7, pitch: 1.25, for: 'whale.up breaks the surface' }, { t: 5.4, s: 'chime', db: -5, for: 'the moon comes back' }] },
  words: [{ t: 5.6, text: 'It only came up\nto *look.*', y: .70, size: 84 }],

  draw(t, m, D) {
    const { W, H } = D, SEA = 1190, up = m['whale.up'], wx = D.lerp(350, 760, D.clamp((t - 1.4) / 3.35)), wy = SEA + 330 - up * 800;
    D.mark('moon', [590, 690, 410, 410]); D.mark('whale', [wx, wy, 620, 300]);
    D.layer(.12, (g) => { for (let i = 0; i < 90; i++) { const a = .25 + .6 * D.rnd(i + 50) * (.7 + .3 * Math.sin(t * 1.3 + i)); g.fillStyle = `rgba(220,232,255,${a * .7})`; g.beginPath(); g.arc(D.rnd(i) * 1300 - 110, D.rnd(i + 200) * 1000, .8 + 2 * D.rnd(i + 400) ** 3, 0, 7); g.fill(); } });
    D.layer(.3, (g) => { const r = 205, q = g.createRadialGradient(590, 690, r * .8, 590, 690, 760); q.addColorStop(0, `rgba(255,226,170,${.34 * m['light.moon']})`); q.addColorStop(1, 'rgba(255,226,170,0)'); g.fillStyle = q; g.fillRect(-200, -100, W + 400, 1500); D.solid(D.path((p) => p.arc(590, 690, r, 0, 7)), '#f3dfb4', { x: 590, y: 690, r, shade: .22, rim: .3, glow: 46 * m['light.moon'] }); g.fillStyle = 'rgba(190,150,100,.20)'; for (const [x, y, s] of [[520, 640, 36], [662, 752, 50], [585, 800, 20], [676, 618, 19]]) { g.beginPath(); g.arc(x, y, s, 0, 7); g.fill(); } });
    D.layer(.5, (g) => { for (const [k, c, o] of [[0, '#16304a', 0], [1, '#0f2439', 70]]) { g.fillStyle = c; g.beginPath(); g.moveTo(-300, 1400); for (let x = -300; x <= 1400; x += 20) g.lineTo(x, 1090 + o - 90 * D.wander(x / 260 + k * 9, k + 3)); g.lineTo(1400, 1400); g.fill(); } });
    const wave = (g, y, amp, sp, c0, c1, k) => { const f = (x) => y + amp * Math.sin(x / 130 + t * sp + k) + amp * .5 * Math.sin(x / 61 - t * sp * 1.3 + k * 2) - 46 * m.swell * Math.exp(-(((x - 760) / 190) ** 2)); const p = new Path2D(); p.moveTo(-300, 2300); for (let x = -300; x <= 1400; x += 12) p.lineTo(x, f(x)); p.lineTo(1400, 2300); p.closePath(); const q = g.createLinearGradient(0, y, 0, y + 560); q.addColorStop(0, c0); q.addColorStop(1, c1); g.fillStyle = q; g.fill(p); g.save(); g.clip(p); const s = g.createLinearGradient(330, 0, 1060, 0); s.addColorStop(0, 'rgba(255,226,170,0)'); s.addColorStop(.5, 'rgba(255,226,170,.85)'); s.addColorStop(1, 'rgba(255,226,170,0)'); g.strokeStyle = s; g.lineWidth = 5; g.beginPath(); for (let x = -300; x <= 1400; x += 12) g.lineTo(x, f(x)); g.stroke(); g.restore(); };
    D.layer(.9, (g) => wave(g, SEA - 34, 11, .7, '#1f5270', '#0d2b42', 0));
    // the whale: body, belly, fin and a tail that arrives late
    D.layer(1, (g) => { g.save(); g.translate(wx, wy); g.rotate(m['whale.tilt']); const sk = '#3d6d8f';
      g.save(); g.translate(-250, 12); g.rotate(m.tail * .9); D.solid(D.path((p) => { p.moveTo(30, -40); p.quadraticCurveTo(-110, -26, -190, -8); p.bezierCurveTo(-235, -70, -300, -92, -345, -78); p.bezierCurveTo(-315, -30, -290, 0, -262, 12); p.bezierCurveTo(-292, 36, -312, 70, -330, 112); p.bezierCurveTo(-270, 112, -215, 74, -188, 26); p.quadraticCurveTo(-100, 40, 30, 46); p.closePath(); }), sk, { x: 10, y: -10, r: 250, rim: .25 }); g.restore();
      const body = D.path((p) => { p.moveTo(-262, -24); p.bezierCurveTo(-120, -122, 90, -150, 220, -96); p.bezierCurveTo(300, -62, 318, 8, 262, 46); p.bezierCurveTo(130, 128, -120, 116, -262, 52); p.closePath(); }); D.solid(body, sk, { x: 20, y: -10, r: 250 });
      g.save(); g.clip(body); g.fillStyle = '#d9e3e2'; g.globalAlpha = .88; g.beginPath(); g.moveTo(330, 10); g.bezierCurveTo(210, 46, 60, 40, -120, 70); g.lineTo(-120, 200); g.lineTo(340, 200); g.fill(); g.globalAlpha = .35; g.strokeStyle = '#35536a'; g.lineWidth = 3; for (let i = 0; i < 6; i++) { g.beginPath(); g.moveTo(285 - i * 6, 34 + i * 12); g.bezierCurveTo(180, 60 + i * 12, 60, 56 + i * 13, -70, 80 + i * 9); g.stroke(); } g.restore();
      g.fillStyle = '#0b1722'; g.beginPath(); g.arc(196, -6, 8, 0, 7); g.fill(); g.fillStyle = '#fff'; g.beginPath(); g.arc(199, -9, 2.6, 0, 7); g.fill();
      g.save(); g.translate(60, 50); g.rotate(.5 + m.fin * .8); D.solid(D.path((p) => { p.moveTo(-34, -8); p.bezierCurveTo(-60, 70, -110, 130, -168, 160); p.bezierCurveTo(-90, 160, 10, 110, 42, 0); p.closePath(); }), '#33607f', { x: -50, y: 70, r: 110 }); g.restore(); g.restore(); });
    // water thrown up: each drop is a small arc worked out from its own launch moment
    const spray = (g, t0, x0, n, pow, seed) => { const s = t - t0; if (s < 0 || s > 1.9) return; for (let i = 0; i < n; i++) { const a = (D.rnd(seed + i) - .5) * 1.5, v = pow * (.35 + D.rnd(seed + i + 99)), x = x0 + (D.rnd(seed + i + 40) - .5) * 190 + Math.sin(a) * v * s, y = SEA + 10 - D.rnd(seed + i + 61) * 26 - Math.cos(a) * v * s + 900 * s * s; if (y > SEA + 12 || s < .03 * D.rnd(seed + i + 3)) continue; g.fillStyle = `rgba(255,236,204,${.9 * (1 - s / 1.9)})`; g.beginPath(); g.arc(x, y, 2 + 6 * D.rnd(seed + i + 7) ** 2, 0, 7); g.fill(); } };
    D.layer(1, (g) => { spray(g, 2.1, 470, 46, 620, 10); spray(g, 4.72, 770, 90, 980, 500); });
    D.layer(1.15, (g) => { wave(g, SEA + 34, 14, .9, '#174661', '#071a2a', 2); if (m.ring > 0) for (let i = 0; i < 3; i++) { g.strokeStyle = `rgba(255,232,190,${.5 * (1 - m.ring)})`; g.lineWidth = 4; g.beginPath(); g.ellipse(760, SEA + 90, 60 + 420 * m.ring * (1 - i * .24), 10 + 44 * m.ring * (1 - i * .24), 0, 0, 7); g.stroke(); } });
    D.layer(1.5, (g) => wave(g, SEA + 190, 18, 1.1, '#0d3149', '#04101b', 5));
  },
});
