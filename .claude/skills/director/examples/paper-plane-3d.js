// Paper plane: it gathers itself on a desk at dusk, flies once, and lands on the books.
film({
  title: 'Paper plane', seconds: 8, stage: '3d', size: [1080, 1920],
  look: { light: 'window', floor: '#4a3325', accent: '#ffc27a' },
  lens: { blur: .55 },

  moves: {
    'plane.x': [{ t: 0, v: -1.15 }, { t: .7, v: -1.15 }, { t: 3.5, v: 1.22, ease: 'launch', pull: .13, wind: .42, sound: 'whoosh-big' }],
    'plane.y': [{ t: 0, v: .24 }, { t: 1.92, v: .24 }, { t: 2.75, v: 1.62, ease: 'out', quiet: 'same move as plane.x' }, { t: 3.56, v: .98, ease: 'fall', sound: 'tap', db: 3 }],
    'plane.pitch': [{ t: 0, v: .05 }, { t: .8, v: .05 }, { t: 1.7, v: .20, ease: 'soft', sound: 'paper', db: -3 }, { t: 2.1, v: .62, ease: 'out', quiet: 'same move as plane.x' }, { t: 3.2, v: -.30, ease: 'soft', quiet: 'same move as plane.x' }, { t: 3.62, v: 0, ease: 'out', quiet: 'the landing' }],
    'plane.slide': [{ t: 3.5, v: 0 }, { t: 4.3, v: .22, ease: 'out', sound: 'slide', at: 3.64, db: -3 }],
    'cover': [{ t: 3.56, v: 0 }, { t: 3.66, v: -.030, ease: 'out', quiet: 'the landing' }, { t: 4.2, v: 0, ease: 'settle', quiet: 'the landing' }],
    'bulb': [{ t: 4.95, v: 0 }, { t: 5.02, v: 1.3, ease: 'out', sound: 'click' }, { t: 5.5, v: 1, ease: 'soft', quiet: 'the click' }],
    'cord': [{ t: 4.5, v: 0 }, { t: 4.92, v: .13, ease: 'soft', sound: 'creak', db: -9, len: .5 }, { t: 5.15, v: 0, ease: 'out', quiet: 'the click' }],
  },
  follows: {
    wings: { of: 'plane.y', swing: 2.3, damp: .20, gain: .75 },                       // wing tips trail the climb, then rock after the landing
    cordSwing: { of: 'cord', swing: 1.5, damp: .10, gain: 2.6 },
  },
  light: {
    key: [{ t: 0, v: 1 }, { t: 4.2, v: 1 }, { t: 5.0, v: .42 }],                       // the window fades...
    backdrop: [{ t: 0, v: 1 }, { t: 5.0, v: .45 }],
    lamp: [{ t: 4.95, v: 0 }, { t: 5.03, v: 1.25, ease: 'out' }, { t: 5.6, v: 1 }],     // ...and the lamp takes over
  },
  focus: [{ t: 0, on: 'plane' }],
  camera: [
    { t: 0, look: [-.95, .45, 0], from: [-.55, .22, 1], wide: 2.5 }, { t: 1.5, look: [-1.0, .42, 0], from: [-.50, .16, 1], wide: 2.15 },
    { t: 3.3, look: [.95, 1.0, 0], from: [-.05, .20, 1], wide: 3.5 }, { t: 4.9, look: [1.65, .95, 0], from: [.12, .20, 1], wide: 2.9 }, { t: 8, look: [1.68, .98, 0], from: [.26, .15, 1], wide: 2.45, ease: 'soft' },
  ],
  sound: { bed: 'warm', hush: [[1.55, 1.95]], cues: [{ t: 5.06, s: 'power-up', db: -8, len: .8, for: 'lamp' }] },
  words: [{ t: 5.7, text: 'Small paper.\n*Long way.*', y: .13, size: 92 }],

  setup(D) {
    const T = D.THREE; D.floor(undefined, { rough: .55 });
    // the plane: a keel and two wings that can bend
    const tri = (...p) => { const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(p.flat(), 3)); g.computeVertexNormals(); return g; };
    const paper = D.mat('#f4efe4', { rough: .75, side: T.DoubleSide, emissive: new T.Color('#f4efe4'), emissiveIntensity: .05 });
    D.plane = D.group(); D.mark('plane', D.plane); const N = [.82, .04, 0], K = [-.66, -.20, 0];
    D.wingsG = [-1, 1].map((s) => { const a = [-.68, .10, .05 * s]; D.add(tri(N, a, K), paper, [0, 0, 0], D.plane); const g = D.group([0, .04, 0], D.plane); D.add(tri([.82, 0, 0], [-.68, .06, .05 * s], [-.74, .10, .60 * s]), paper, [0, 0, 0], g); D.add(tri([.10, .03, .28 * s], [-.74, .10, .60 * s], [-.75, .26, .58 * s]), paper, [0, 0, 0], g); return g; });
    D.contact(D.plane, .62, 0, .55);
    // the books it lands on
    D.books = D.group([1.35, 0, 0]); [['#7c2f2a', 1.5, .20, .02], ['#24435a', 1.36, .17, -.10], ['#c08a3e', 1.22, .15, .07]].reduce((y, [c, w, h, r]) => { const b = D.group([0, y, 0], D.books); b.rotation.y = r; D.add(D.box(w, h, .98, .03), D.mat(c, { rough: .7 }), [0, h / 2, 0], b); D.add(D.box(w - .05, h - .06, .97, .01), D.mat('#e9dfca', { rough: .9 }), [.045, h / 2, .02], b); return y + h + .002; }, 0);
    D.contact(D.books, 1.05, 0, .8);
    // the lamp
    const brass = D.mat('#b8863f', { rough: .28, metal: 1 }); D.lamp = D.group([2.42, 0, -.55]); D.add(D.turned([[0, 0], [.34, 0], [.34, .04], [.06, .09], [.035, .14], [.03, 1.9], [0, 1.9]]), brass, [0, 0, 0], D.lamp);
    D.add(D.turned([[.14, .52], [.46, 0], [.45, 0], [.13, .51]]), D.mat('#2f5a48', { rough: .35, clearcoat: .6, side: T.DoubleSide }), [0, 1.62, 0], D.lamp); D.bulb = D.glow('#ffd08a', 0); D.add(new T.SphereGeometry(.13, 32, 24), D.bulb, [0, 1.74, 0], D.lamp);
    D.cord = D.group([.22, 1.66, .2], D.lamp); D.add(new T.CylinderGeometry(.006, .006, .42, 8), brass, [0, -.21, 0], D.cord); D.add(new T.SphereGeometry(.028, 20, 16), brass, [0, -.44, 0], D.cord); D.contact(D.lamp, .5, 0, .6);
    D.warm = new T.PointLight('#ffb765', 0, 0, 1.2); D.warm.position.set(0, 1.5, .1); D.lamp.add(D.warm);
    // a mug far back and specks in the window light, for depth
    D.add(D.turned([[0, 0], [.24, 0], [.26, .03], [.26, .56], [.23, .56], [.23, .05], [0, .05]]), D.mat('#8a98a5', { rough: .4 }), [-.35, 0, -1.9]); D.dust(90, [6, 3, 4], [0, 1.3, 0], undefined, .35);
  },
  draw(t, m, D) {
    const sway = .012 * Math.sin(t * 2.1); D.plane.position.set(m['plane.x'] + m['plane.slide'], m['plane.y'] - .2, 0); D.plane.rotation.set(m.wings * .5 + sway, .12, m['plane.pitch']);
    D.wingsG.forEach((g, i) => { g.rotation.x = (i ? -1 : 1) * (.10 + m.wings); });
    D.books.children[2].position.y = .374 + m.cover; D.cord.position.y = 1.66 - m.cord; D.cord.rotation.z = m.cordSwing;
    D.bulb.power(7 * m.bulb); D.warm.intensity = 5 * m['light.lamp'];
  },
});
