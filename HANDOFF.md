# Handoff: Stay on the Line (spoilers)

Branch `claude/brave-feynman-tr4oi8`; everything finished is pushed there. Spec `docs/design.md`, tasks `docs/plan.md`, how to build a chapter `docs/building.md`.
Older notes (decisions, failed attempts): `git show 24937da:HANDOFF.md`.

**The game is finished: six chapters, four endings.** `node test/play.mjs` plays all four from the first ring (21 to 27 minutes each, by a player that never hesitates); random play passes on every checkpoint of every chapter.

## Chapter 4

- Finished. `node test/play.mjs 4 --units=0|1|3` and random play pass. Every scene looked at.
- Fairness, by a player made of code: careful or hesitant gets behind all three every time; spotted at three metres and running, 5 of 12 get away when they react in 0.4 s, 4 of 12 in 1 s, none in 1.6 s (units go where they last saw or heard you, not where you are); walking up to a face is caught.

## Chapters 5 and 6 (task 7)

- Chapter 5 is finished: `node test/play.mjs 5 --units=0|1|3`, random play seeds 1 to 4. Every scene looked at. Busiest view 153 draw calls, 220 000 triangles (all fourteen in the queue). One loud scare: every phone at once, after the log.
- Chapter 6, `src/levels/6-door.js`, is finished: lift, ten neighbours, the flat, the three ways out, and the endings `unit31` and `nfa`
  (checkpoint `nfa`, also where hanging up on the last call leads). `node test/play.mjs 6 --ending=unit31|nfa` plays them; random play passes
  with seeds 1 to 4; standing still for minutes gets nobody stuck. Every scene looked at, light on and off.
- No loud scare in it. Busiest views: the open door 216 draw calls, 91 000 triangles; the crowd in the doorway 139 and 99 000; the corridor with the light on 110 and 108 000.
- Nothing is drawn of the flat until you are near its door (`home.visible`). `reach()` lifts the officer's right arm to a point.
- The tape look follows the grain: `fx.grain` near 0 takes the scan lines and dark corners away (`render.js`).
- While `g.onHang` is set the screen says "H Hold to hang up"; on touch it is a thumb button.
- By touch: the flat and the last call, on three emulated phones. With a real pause: the flat and three moments of the last call.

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
  - 5: in the queue, about number eight, when they know that walking is safe. **Fixed:** he knocks at the door behind, every head turns to look past you, and he is the last in the line. Look away and it is shorter, and he is nearer. Touch him and he has you; at number one they are all gone. On the call nothing can hurt them: they have to say what was said to them in chapters 1 and 2.
  - 6: at the third neighbour, when they see that they only talk. From there it is dark behind, they come along, and they stand in the doorway of 94. In the last call, once they see that nobody touches them; he begs from there on, and staying is the ending.
- README: done. Final build (`node build.mjs`): all four endings from the first ring, the double-click file in real time, and `dist/web` in a sandboxed frame, with and without pointer lock.
- Private artifact "Stay on the line": made from `dist/web` on 2026-12-26. Its host does not serve `game.bin` to visitors on a public link, so to hand the game to somebody use `dist/stay-on-the-line.html`.

## Leftovers

- Dark stripes on the phone hand's fingertips in the underpass, visible only when enlarged.
- Busiest views, in draw calls (the plan's limit is 220; half of them are shadows): chapter 1 229; chapter 2 304 in flat 52, 289 in the fifth-floor corridor; chapter 3 240; chapter 4 259; chapter 6 251 in the flat. At most 220 000 triangles (limit 200 000). Middle of all views: 35 to 169 calls.
- Checked on emulated phones only (Pixel 7, iPhone SE, chapters 1 and 6): touch. Checked in real time, once, chapter 1: the double-click file.
- Never checked by anybody: the sound by ear, a real graphics card, a real phone, how long a person takes (the README's "about an hour" is a guess), whether a person is frightened.

## Exact next steps

Nothing is left of `docs/plan.md`. The one thing worth doing next: play it once with headphones, on a computer with a graphics card, and write down where it is too loud, too quiet or too slow.
