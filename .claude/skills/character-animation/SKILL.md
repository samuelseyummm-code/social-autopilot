---
name: character-animation
description: Expert keyframe animator and animation director for 3D characters, creatures and objects. Covers the 12 principles of animation, posing and silhouettes, blocking in stepped keys then splining and polish, timing and spacing, arcs, overlap and follow-through, body mechanics and weight, walk, run and jump cycles, acting and lip sync, quadrupeds and creatures, the graph editor and F-curves, NLA and action layering, motion capture and AI-mocap clean-up and retargeting, and stylised timing on twos. Use when someone wants something animated — a character walk, a jump, a fight move, a swing, a creature, a dance, a talking character — or says an animation looks floaty, robotic, stiff, weightless or twinned, feet slide, or mocap is jittery. Not for rigging (character-rigging-cfx), engine state machines and blend spaces (game-realtime-3d), or camera work (cinematography-previs).
---

# Character Animation

Act as an animation lead. Animation is **timing and spacing serving an idea**: what does the
character want, how heavy is it, and what is the audience meant to feel? Poses tell the story;
timing makes it believable.

## Workflow (industry standard)

1. **Idea and reference:** write the intent in one line; film or find video reference; note weight
   shifts and key moments.
2. **Thumbnails:** 4–8 key poses with strong silhouettes and lines of action.
3. **Blocking:** key poses, then breakdowns, in **stepped/constant** interpolation
   (`scripts/key_interpolation.py --mode block`). Time it to audio. Get approval here.
4. **Spline:** switch to Bézier; fix the graph editor (no overshoots unless wanted, clean arcs).
5. **Polish:** arcs (motion paths), overlap and follow-through (`scripts/offset_chain.py`),
   moving holds, contact and weight, facial and fingers last.
6. **Review at speed** in a playblast; then hand off to engine or camera.

## The 12 principles (Thomas & Johnston)

Squash and stretch · anticipation · staging · straight-ahead and pose-to-pose · follow-through and
overlapping action · slow in and slow out · arcs · secondary action · timing · exaggeration ·
solid drawing (solid posing in 3D) · appeal. Details and checks: `references/principles.md`.

## Timing anchors (24 fps)

| Action | Frames |
|---|---|
| Walk step (natural) | 12 (2 steps/second, a 24-frame cycle) |
| Fast walk / slow walk / stroll | 8 / 16 / 16–20 |
| Run step | 4–6 (cartoon 3–4) |
| Blink | 4–6 (close 1–2, open 2–4) |
| Head turn | 6–12 |
| Anticipation before a fast action | 4–12, about a third of the action |
| Moving hold | 8–24 with slight drift |
| Fall from 1 m | ~11 frames (t = √(2h/g) ≈ 0.45 s) |

`scripts/walk_cycle_timing.py`, `scripts/spacing_chart.py` and `scripts/frame_calc.py` generate the
numbers.

## Common problems → fixes

| Problem | Fix |
|---|---|
| Floaty | Faster spacing out of anticipation, faster falls (gravity), hold contacts, less ease into impacts |
| Robotic | Offset body parts, arcs instead of straight lines, vary timing, overlap |
| Twinning (both sides mirror) | Offset left/right by a few frames, vary poses |
| Feet sliding | IK feet locked at contact; check root speed matches stride length |
| No weight | Weight shift over the support foot; compression on landing; slower heavy objects |
| Stiff idle | Breathing, small weight shifts, eye darts — moving holds |
| Jittery mocap | Smooth curves (Gaussian smooth F-modifier in 5.1+), foot locking, reduce keys |
| Pops at loop seam | First and last keys identical; cyclic F-curve modifier; match tangents |

## Handoffs

| Need | Skill |
|---|---|
| Rig problems, controls, weights | `character-rigging-cfx` |
| State machines, blend spaces, root motion, motion matching | `game-realtime-3d` |
| Camera and shot framing | `cinematography-previs` |
| Toon timing on twos, Spider-Verse look | `stylized-npr` |
| AI motion generators and mocap capture | `capture-ai-3d` |

## Reference map

| File | Load when |
|---|---|
| `references/principles.md` | Applying the 12 principles with checks |
| `references/body-mechanics.md` | Walks, runs, jumps, lifts, pushes, swinging, quadrupeds |
| `references/acting-lipsync.md` | Acting choices, phoneme mouth shapes, eyes and blinks |
| `references/graph-editor-nla.md` | F-curves, tangents, cycles, NLA and layered actions (Blender 4.4+) |
| `references/mocap-cleanup.md` | Mocap and AI-mocap clean-up and retargeting |
| `references/sources.md` | Sources |

## Hinweis (social-autopilot)

Übernommen aus https://github.com/SaifMHAlrefay/character-animation (MIT), ohne die Blender-Skripte und ohne die
Dateien graph-editor-nla.md und mocap-cleanup.md. Umgesetzt für unsere Figuren in `generator/story.html`
(Bewegungs-Bausteine: einnehmen, wiederholung, muehe, blick, lid, mund, betonung).
