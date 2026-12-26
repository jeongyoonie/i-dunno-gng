# Handoff: Stay on the Line (spoilers)

Branch `claude/brave-feynman-tr4oi8`; everything finished is pushed there. Spec `docs/design.md`, tasks `docs/plan.md`, how to build a chapter `docs/building.md`.
Older notes (decisions, failed attempts): `git show 24937da:HANDOFF.md`.

**Done**
- Engine, build, test kit, sound and voice files. Chapters 1, 2 and 3: `node test/play.mjs 1 2 3` passes, random play (`test/monkey.mjs`) passed.
- Officer, held, neighbours, both units, the player's double, first-person hands: built and in the game.

## Chapter 4

- `node test/play.mjs 4` passes, start to end. Being finished now: random play, fairness, draw calls, a look at every scene.

## Chapters 5 and 6 (task 7)

- Being written now, in a second worktree on the local branch `task7`, pushed to the same branch scene by scene.

## Task 8

- Not started: all four endings from the first ring, fear pass, README, final build, private artifact.

## Leftovers

- `docs/assets.md` lacks the new clips (`you` walk; units `run`, `gasp`, `torch`/`beam`). Black patches on the phone hand's fingertips in the underpass. The neighbours' `reveal` was seen only in the test room.
- Random play and draw calls have not been run since the people and chapter 4 were merged. Up to 373 draw calls in flat 52 (the plan's limit is 220).
- Never checked by anybody: the sound by ear, a real graphics card, touch.

## Exact next steps

1. `npm ci && node build.mjs --dev`.
2. Finish whatever is marked unfinished above, in that order: chapter 4, task 7, task 8.
