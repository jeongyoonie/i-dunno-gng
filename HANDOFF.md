# Handoff: Stay on the Line (spoilers)

26 December 2026, 10:50 UTC. Stopped at the user's request, close to the usage limit. **Not pushed:** `origin/claude/brave-feynman-tr4oi8` ends at `24937da`; everything after it exists only in this container, on `worktree-agent-a73c8260bacc0f1a1` (folder `.claude/worktrees/agent-a73c8260bacc0f1a1`).
Spec `docs/design.md`, tasks `docs/plan.md`, how to build a chapter `docs/building.md`. Older notes (decisions, failed attempts): `git show 24937da:HANDOFF.md`.

**Done**
- Engine, build, test kit, sound and voice files. Chapters 1, 2 and 3: `node test/play.mjs 1 2 3` passes, random play (`test/monkey.mjs`) passed.
- Officer, held, neighbours, both units, the player's double, first-person hands: built and in the game.

**Half-done**
- Chapter 4 (car park): `node test/play.mjs 4` passes once, start to end. Stopped before random play, fairness, draw calls and a look at every scene; I have seen none of its pictures.
- Last polish on the people: one agent finishing on `worktree-agent-af242971d5388fa71`; its commits after `fb369ca` are not merged here yet.

**Not started**
- Chapters 5 and 6 with the four endings and `src/levels/desk.js` (task 7). `node test/play.mjs` without numbers must fail until then.
- Task 8: all four endings played through, fear pass, final build, private artifact.
- Never checked by anybody: the sound by ear, a real graphics card, touch. Up to 373 draw calls in flat 52 (the plan's limit is 220).

**Files changed since `3f4c872`**
- `src/levels/3-estate.js`, `4-carpark.js`, `index.js`; `test/play/3.mjs`, `4.mjs`, `test/play.mjs`, `test/lab.js`; `README.md`
- `assets/char/{hands,you,neighbour_a,neighbour_b,neighbour_c,unit_para,unit_pc}.glb`; `tools/people.py`, `body.py`
- `src/actors/{actor,held,unit}.js`; `src/engine/{game,materials,models,phone,player,render,ui,world}.js`

**Exact next steps**
1. `git push origin HEAD:claude/brave-feynman-tr4oi8` from the folder above, once the user allows it.
2. Finish chapter 4: `node test/monkey.mjs 4 --seed=1` to 4, pictures (`node test/play.mjs 4 --shots`), every fight as runner, walker and somebody who freezes for a second.
3. Task 7, one agent, starting from the branch. Then task 8.
