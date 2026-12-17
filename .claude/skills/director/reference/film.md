# film.js, the whole toolkit

One plain script with one call. Units: seconds; in 3d, world units with the floor at y = 0 and the hero about 1 to 2
units tall; in 2d, pixels on the 1080x1920 stage.

```js
film({
  title: 'Name', seconds: 8, stage: '3d', size: [1080, 1920],          // 1920x1080 and 1080x1080 work too
  look:  { light: 'window', floor: '#4a3325', accent: '#ffc27a' },
  lens:  { blur: .5, bloom: .5, exposure: 1, grain: .028, vignette: .42, saturation: 1.06 },   // all optional
  moves: { 'lid.angle': [{ t: 0, v: 0 }, { t: .9, v: 0 }, { t: 2, v: 1.9, ease: 'launch', pull: .12, sound: 'creak' }] },
  follows: { tag: { of: 'lid.angle', swing: 1.8, damp: .2, gain: 1 } },
  light: { key: [{ t: 0, v: 1 }, { t: 2, v: 1.4 }], backdrop: [...], lamp: [...] },
  focus: [{ t: 0, on: 'box' }, { t: 2.4, on: 'ring', over: .6 }],
  camera: [{ t: 0, look: [0, .8, 0], from: [-.4, .25, 1], wide: 2.8 }, { t: 3, look: [0, 1, 0], from: [.2, .2, 1], wide: 2 }],
  sound: { bed: 'warm', hush: [[1.5, 1.9]], cues: [{ t: 2.4, s: 'chime', for: 'the ring catches the light' }] },
  words: [{ t: 5.5, text: 'One line.\n*This part in the accent.*', y: .14, size: 88 }],
  setup(D) { /* build once */ },
  draw(t, m, D) { /* pose everything from m */ },
});
```

## Movement: `moves`

Each move is a list of keys. `m['lid.angle']` in `draw` is its value now. Values: number, `[x, y, z]`, or `'#hex'`.

| On a key | Meaning |
|---|---|
| `ease` | how it gets **to** this key (below). Default `io` |
| `pull: .12` | winds back first by 12% of the distance. `wind: .36` is the share of the time spent on it. Default ease becomes `launch`; for lids, doors and heavy things write `ease: 'io'` |
| `sound`, `db`, `pitch`, `len`, `pan`, `at` | the sound this move makes. Air sounds sit on the fastest moment, the rest on the landing. `at: 'start' / 'peak' / 'land' / seconds` overrides |
| `quiet: 'why'` | this one needs no sound (it is part of a move that has one, or too small to hear) |
| `why: '...'` | allows a steady speed, for real machines only (a clock hand, a conveyor) |

Eases: `io` most moves. `soft` light, camera, big slow things. `snap` switches and lids. `out` arriving. `in` leaving.
`launch` bursts out and coasts. `fall` gravity, lands at full speed (must have a sound). `settle` heavy, a touch too far
then back. `hold` a cut. `flow` passes through the key without stopping (camera default).

Start the key list with the resting value at t 0, and repeat the value at the moment the move begins.

**`follows`**: a loose part hung on a move. `m.tag` is 0 at rest, trails behind while the parent moves, swings past, then
settles. Add it to a rotation or offset: `tag.rotation.z = m.tag`. Its size is in the parent's units, so use `gain` to
scale it. `swing` = swings per second (heavy .8, light 2.5). `damp` .1 long swing, .4 short.

Small idle life is fine straight from `t`: `.02 * Math.sin(t * 2)` or `D.wander(t, seed)` (smooth, -1 to 1). Anything
that travels belongs in `moves`. `D.part(t, a, b, 'out')` gives 0 to 1 between two times, for staggering many pieces:
`D.part(t, 2 + i * .06, 2.6 + i * .06)`. Chance: `D.rnd(n)`, the same number for the same n. Never Math.random.
Particles: work each one out from its own launch time (position = start + speed * s - gravity * s * s).

## Light

`look.light`: `pool` one lamp from above, dark room. `window` warm side light through panes. `dusk` low orange sun,
violet sky. `backlit` light from behind one side, edges glow, the front stays dim (best for glass, smoke, leaves, anything that glows). `day` soft and open. Override any of: `key fill rim backdrop top
floor` (colours), `keyP fillP rimP` (strength), `from: [x, y, z]` (where the key stands, relative to the focus), `haze`
(.02 clear, .08 foggy), `edge` (how bright the world is away from the focus, .3 to .7), `radius`, `accent`, `font`.

The key light, sharp focus and brightness all follow the `focus` track by themselves. `focus.on` is a name given with
`D.mark('ring', object)`.

`light` channels are keys like moves. Built in, as multipliers where 1 is normal: `key fill rim backdrop exposure`; also
`angle`, `color` (hex), `from`. Any other name is yours: read `m['light.lamp']` and apply it.

## Camera

3d: `look` the point in the middle of frame, `from` the direction the camera stands in (`[0, .2, 1]` is in front, a bit
up), `wide` how many units fit **across** the frame. Portrait frames are narrow and tall: a hero 1.4 wide needs `wide`
about 2.2, and the height you see is `wide * 1.78`. In a wide 1920x1080 film the height is only `wide * .56`, so raise `wide`. Optional `fov` (20 long lens, 30 normal, 45 wide), `roll`. Or `pos`
for an exact place. `look` may be a mark name in every key (`look: 'ball'`) to track it rigidly, but points feel calmer.
The hero can sit a little above or below the middle: shift `look.y`.

2d: `pos: [x, y]` the stage point in the middle, `zoom`. Layers move by their depth, which gives the parallax.

## Sound

All made by the skill, free to use. Sounds: `air whoosh whoosh-big flutter slide paper` (air and friction),
`tick click tap knock clunk pop thud hit` (contacts, light to heavy), `glass chime shimmer` (bright),
`spark crackle power-up power-down rumble riser creak` (energy), `drop splash pour` (water).
Levels are already balanced; `db: -6` quieter, `3` louder. `pitch: .8` bigger or deeper, `1.3` smaller. `len: .5` shorter.
A `riser` ends on its time, so put it on the payoff's time. `rumble`, `shimmer` sit centred on theirs.

Beds: `warm wonder night tense bright air`. `hush: [[a, b]]` silences the bed between two times. `bed: { s: 'night', db: -3 }`.
`cues` are for things that are not a move or light key (a lamp coming on, a reveal). Give each a `for`.

## Words

Optional. `*stars*` use the accent colour, `\n` breaks the line, `y` is the top as a share of the height (.10 to .72),
`out` when it leaves (leave it off for the last line, so it holds to the end). One or two lines. Leave them up long enough to read.

## Building in 3d (`D.THREE` is three.js r170)

| | |
|---|---|
| `D.add(geometry, material or '#hex', [x, y, z], parent)` | mesh with shadows |
| `D.group([x, y, z], parent)` | a pivot. Put the group where the hinge is and hang parts off it |
| `D.mat('#hex', { rough, metal, glow, clearcoat, transmission, sheen, side })` | anything MeshPhysicalMaterial takes. Glass: `transmission: 1, rough: .05, thickness: .2, ior: 1.45` |
| `D.glow('#hex', power)` | light source look. Change with `mat.power(p)`. 2 to 8 blooms |
| `D.box(w, h, d, radius)` | rounded box. Always round: sharp edges catch no light |
| `D.lathe([[r, y], ...])` smooth profile, `D.turned([[r, y], ...])` exact corners | cups, bottles, bulbs, columns, wheels |
| `D.tube([[x, y, z], ...], radius)` | cables, stems, handles, pipes |
| `D.plate([[x, y], ...] or THREE.Shape, depth, bevel)` | cut-out shapes with thickness: letters, leaves, gears, hulls |
| `D.floor('#hex', { rough, y })` | ground that fades into the backdrop |
| `D.contact(object, radius)` | soft dark patch under it, so it sits on the floor |
| `D.beam(from, to, r0, r1, '#hex', power)` | light you can see in the air. `.aim(a, b)`, `.power(p)` |
| `D.dust(count, [w, h, d], [x, y, z], '#hex', power)` | specks in the light |

`D.scene`, `D.camera`, `D.key`, `D.rim`, `D.fill` are there if you need them. For a lamp in the picture add a
`D.THREE.PointLight(color, 0, 0, 1.2)` beside its glow and drive both from one light channel (intensity 3 to 8).
Smooth organic shapes: `SphereGeometry` scaled, `lathe`, `tube`, `CapsuleGeometry`, or push the vertices of a dense
sphere with `D.wander`. Many copies: `InstancedMesh`, posed in `draw`. Mirrors only reflect soft light, not the scene, so they look flat grey: use velvet, wood, engraving or paint instead.
Store parts on `D` (`D.lid = ...`), not in outer
variables. A pose must be set fresh every frame (`=`, never `+=`).

## Drawing in 2d

`D.g` is a canvas context. Draw back to front, every frame, inside layers:

| | |
|---|---|
| `D.layer(depth, (g) => {...}, { blur, alpha })` | depth .1 sky, .5 hills, 1 the hero's plane, 1.5 in front of it |
| `D.path((p) => { p.moveTo(...); ... })` | a shape to fill |
| `D.solid(path, '#hex', { x, y, r, shade, rim, glow })` | fills it with a lit side, a shaded side and an edge of light. x, y its middle, r its size |
| `D.shadow(x, y, rx, ry, alpha)` | soft ground shadow |
| `D.mark('fox', [x, y, width, height])` in `draw` | where the focus is this frame, and how big the whole hero is, so the checker can tell you if it is cut off or tiny |

Animals and people: draw body, neck and head as one path, and hide every joint under an overlap, so no hard seam shows.
The whole animal, tail included, is in frame at least at the start.

Use curves (`bezierCurveTo`), not stacks of circles. At least four layers of depth. Overlap shapes where they join.
Keep big pale shapes under 90% white so the light has somewhere to go.

## When a check fails

| Says | Do |
|---|---|
| NO FOCAL POINT | darken the floor and props, lower `edge` and `fillP`, dim `light.backdrop`, or make the hero paler. Bigger key power alone lifts everything |
| BURNT OUT | lower `D.glow` power, `lens.bloom`, or use a less white colour |
| TOO DARK | `lens.exposure` 1.2 to 1.5, then `fillP` |
| TINY HERO, CROPPED | change `wide` |
| FOCUS LOST | change `look`, or hand the focus over earlier |
| SILENT, DEAD AIR, LINEAR | fix the track it names |
