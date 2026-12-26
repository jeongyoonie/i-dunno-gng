# Handoff: Stay on the Line (spoilers)

Branch `claude/brave-feynman-tr4oi8`; everything finished is pushed there. Spec `docs/design.md`, tasks `docs/plan.md`, how to build a chapter `docs/building.md`.
Older notes (decisions, failed attempts): `git show 24937da:HANDOFF.md`.

**Done**
- Engine, build, test kit, sound and voice files. Chapters 1, 2 and 3: `node test/play.mjs 1 2 3` passes, random play (`test/monkey.mjs`) passed.
- Officer, held, neighbours, both units, the player's double, first-person hands: built and in the game.

## Chapter 4

- Finished. `node test/play.mjs 4 --units=0|1|3` and random play pass. Every scene looked at.
- Fairness, by a player made of code: careful or hesitant gets behind all three every time; spotted at three metres and running, 5 of 12 get away when they react in 0.4 s, 4 of 12 in 1 s, none in 1.6 s (units go where they last saw or heard you, not where you are); walking up to a face is caught.

## Chapters 5 and 6 (task 7)

- Chapter 5 plays from the first frame to the lift.
- Chapter 6, `src/levels/6-door.js`, is finished: lift, ten neighbours, the flat, the three ways out, and the endings `unit31` and `nfa`
  (checkpoint `nfa`, also where hanging up on the last call leads). `node test/play.mjs 6 --ending=unit31|nfa` plays them; random play passes
  with seeds 1 to 4; standing still for minutes gets nobody stuck. Every scene looked at, light on and off.
- No loud scare in it. Busiest views: the open door 216 draw calls, 91 000 triangles; the crowd in the doorway 139 and 99 000; the corridor with the light on 110 and 108 000.
- Nothing is drawn of the flat until you are near its door (`home.visible`). `reach()` lifts the officer's right arm to a point.
- The tape look follows the grain: `fx.grain` near 0 takes the scan lines and dark corners away (`render.js`).
- While `g.onHang` is set the screen says "H Hold to hang up"; on touch it is a thumb button.
- Nobody has heard any of it, played it by touch, or with a real locked pointer.

### The last call (`src/levels/last.js`, checkpoint `lastcall`)

- Finished. Both endings play (`node test/play.mjs 6 --ending=stay|caller`), every reply waits for ever, hanging up works at six different moments, random play passes. Every scene looked at, to all sides.
- `stay` needs two or three units stood down, `caller` none or one. The screen on the desk says what became of each unit.
- No loud scare in it. Busiest view 97 draw calls, 189 000 triangles.
- `o.day(0..1)` in `desk.js` is the morning; `him.calm = true` keeps an officer from raising the heartbeat.

## Task 8

- Fear pass, chapters 1 to 4: when somebody who knows these games stops being afraid, and what is there for them.
  - 1: at the front door, once he has gone. Eight seconds, then out: left as it is.
  - 2: on the second lap of the stairs, when they know it is a loop. From there every lap has something wrong, then the dark comes up. On the fifth floor, when the first of the held is down: from there the minutes on the phone run, and he comes.
  - 3: among the garages, when crouching works. The one without music is in garage 12, and the door comes down.
  - 4: in the bays, at the second unit, because he was only ever on camera 5. **Fixed:** out of the booth, its light is on behind you and he stands at its window; look away and he is gone. He also attends the second and third stranglings.
- Random play on chapters 1 to 4 again after the engine changes: passes.
- Not started: chapters 5 and 6 in the fear pass, all four endings from the first ring, README, final build, private artifact.

## Leftovers

- Dark stripes on the phone hand's fingertips in the underpass, visible only when enlarged.
- Busiest views, in draw calls (the plan's limit is 220; half of them are shadows): chapter 1 229; chapter 2 304 in flat 52, 289 in the fifth-floor corridor; chapter 3 240; chapter 4 259. At most 217 000 triangles (limit 200 000). Middle of all views: 35 to 169 calls.
- Checked on emulated phones only (Pixel 7, iPhone SE, chapter 1): touch. Checked in real time, once, chapter 1: the double-click file.
- Never checked by anybody: the sound by ear, a real graphics card, a real phone.

## Exact next steps

1. `npm ci && node build.mjs --dev`.
2. Finish whatever is marked unfinished above, in that order: chapter 4, task 7, task 8.
