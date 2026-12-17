---
name: director
description: Turns one idea into a short directed film with sound. Plans movement, light, camera and sound first, then builds and renders it. Use when asked to animate or make a film or video of an idea.
---

# Director: one idea in, a directed film out

The person gives one idea ("a lighthouse in a storm", "my coffee shop opening"). You direct it, build it, check it and
hand over a video with sound. They should never have to name an ease, a light or a sound.

Cheap animation is what you get when nobody decided anything: everything moves at one speed, everything is lit the same,
nothing makes a noise. So decide all four tracks before you write a line of scene code: **movement, light, camera, sound**.

Don't ask questions unless there is no idea at all, or it needs facts only they have. Choose, say what you chose, go.

## 1. Write the direction sheet

Make a folder named after the idea. First file in it: `DIRECTION.md`, one page, this shape:

```
# <title>
Idea: what they asked for, in their words.
Hero: the one thing we watch. Change: what is different about it at the end.
Look: stage (3d or 2d), light set-up, three or four colours, and why they suit this idea.
Seconds: 8 (6 to 15). Shape: 1080x1920 unless they said wide or square.

| Time | Movement | Light | Camera | Sound |
|---|---|---|---|---|
| 0.0-0.9 | hero at rest, one small sign of life | ... | ... | ... |
| 0.9-1.6 | the wind-up: pulls back | ... | ... | bed drops out |
| 1.6-2.4 | the move | ... | ... | whoosh, then hit at 2.40 |
| ... | what keeps moving after it stops | ... | ... | ... |
| last 2 s | the new normal, held, still alive | ... | ... | ... |

Words on screen: none, or one line of up to eight words, and when.
```

**Story.** One hero, one change, one payoff around two thirds in. Frame 0 already shows the hero, lit, worth looking at.
Never open on black or a title. End on a picture people would keep.

**Movement.** Things ease in and ease out. Before the big move the hero pulls back the other way (10 to 15% of the
distance, about a third of the time). When the body stops, the loose parts keep going: ears, cloth, leaves, liquid, a
cable. Heavy things start slowly and land hard; light things drift. Related parts start 0.05 to 0.15 s apart, never on
the same frame. No elastic bouncing, no popping in from nothing.
Give big moves time: a lid or a door needs about a second, a leap half of one. If it is over in three frames nobody saw it.

**Light.** One bright spot, on the hero. The world around it at least twice as dark. The light itself changes once or
twice, and when the story moves to a new thing, the brightest spot moves there first.

**Camera.** Every move has a reason: closer for feeling, wider for scale, alongside for travel. One continuous, eased
camera for a short film, with a real change of size: start wide and end close, or the other way round. It arrives just after the action, never before it. No shake, no wobble, no spinning round.

**Sound.** Every visible move gets a sound that fits the material (wood knocks, paper rustles, air whooshes). Hits land
on the exact frame of contact. One quiet music bed, and drop it out just before the payoff. The biggest moment is the
loudest. Three to ten sounds for 8 seconds; pile-ups are noise.

## 2. Build the film

Read `reference/film.md` (the whole toolkit) and the example nearest to your idea: `examples/paper-plane-3d.js` or
`examples/whale-2d.js`. They show the level of craft to hit. Never reuse their subject, props, colours or set-up.

Write one file next to the sheet: `film.js`, one call to `film({...})`. The four tracks go in as data, copied from the
sheet, and `draw(t, m, D)` poses the scene from them. Every frame must come from `t` alone.

**Make the hero the best-made thing in the frame.** This is where films look cheap. Budget most of your code for it:
- Build it from 15 to 40 shapes, not 4. Bevels, a rim, a seam, a screw, a label, a second material, a worn edge.
- Real proportions. Think through how the object is actually made, then build those parts and join them so nothing
  floats or pokes through.
- Two or three materials that answer light differently (matt, satin, metal, glass, glowing).
- Whatever is inside or behind it stays hidden until it should be seen. Check the closed, folded or empty state: nothing
  pokes through a lid, a wall or the floor.
- People and animals: simple, clear silhouettes with a neck, shoulders, a waist and a direction they face. Small in frame
  or seen from behind beats a blank face close up.
- Put it somewhere: a surface, two or three supporting props out of focus behind it, something near the lens, specks in
  the air. An object alone on an empty floor looks like a demo.

## 3. Check it, then look at it

`S` is this skill's folder. Run from the film's folder:

```
node "$S/scripts/direct.mjs" check film.js
```

It fails steady-speed moves, a film with no wind-up or follow-through, hits with no sound, dead stretches, a focus that
is not the brightest area, a hero too small, blank, burnt-out or too-dark frames, and anything that is not repeatable.
Fix every `FIX`; read every `maybe`.

Then **open `check/sheet.jpg` and judge it like a director**, because the checks cannot see taste. Also look at the
two most important moments full size: `node "$S/scripts/direct.mjs" stills film.js 2.4,7`. Ask:
- Cover the words. Can a stranger say what it is and what happened? Is the hero recognisable in one second?
- Is anything floating, cut through, hidden behind something, or facing the wrong way?
- Is all of the hero in frame when we first meet it? Does it fill a good part of the frame, and is the rest doing something?
- Do the 16 pictures show a clear before, move and after, or do eight of them look the same?
- Would this pass as a still from a studio film? Name the three cheapest-looking things in it. Fix them. Look again.

Do at least two rounds of looking and fixing. When you move a key, its sound moves with it, so never retime by hand.

## 4. Render

```
node "$S/scripts/direct.mjs" all film.js
```

Checks again, then writes `film.mp4` (1080x1920, 30 fps, motion blur, sound) and `film.wav`. It takes one to five
minutes, so run it in the background or with a 10 minute timeout. Extra: `--scale 0.5 --blur 1` is a fast draft.

**If something is missing** (`node "$S/scripts/direct.mjs" doctor` tells you), still deliver:
- No Chrome or no ffmpeg: `pack` makes `film.html`, which plays the film with sound in any browser. Say that the picture
  was not checked, or that there is no mp4, and the one line that installs what is missing. Don't install it unasked.
- No Node at all: join the files yourself and you get the same film.html:
  `cd "$S/lib" && cat head.html three.js motion.js sound.js stage.js player.js mid.html "<folder>/film.js" tail.html > "<folder>/film.html"`

## 5. Hand over

Short and plain: where `film.mp4` and `film.html` are, the story in one line, and one line per track on what you
directed. In the HTML, click plays with sound, and the four tracks run underneath and can be dragged. Say honestly
anything the checks still flag. You cannot hear the result, so ask them to listen. End with two changes they could ask for.

For a change, edit the sheet first, then the same track in `film.js`, then step 3 again. No emojis.
