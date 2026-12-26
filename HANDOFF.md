# Handoff

State on 26 December 2026, 05:05 UTC, branch `claude/brave-feynman-tr4oi8`. Checked against the files and by running the tests, except where it says otherwise.
**Contains spoilers.** The whole story is in `docs/design.md`.

## Goal

Finish **Stay on the Line**: a first-person story horror game in the browser, 45 to 60 minutes, six chapters, four endings, frightening enough for people who have finished
Cry of Fear, Silent Hill and Manhunt. One HTML file, plus a private artifact. The user wants two or three subagents at a time, more only if a task really needs it.

**Today chapter 1 of 6 is complete.** Chapter 2 has its first two scenes, the ninth floor and the stairwell. The stairs go round for ever, because the way out of them is not written yet.

## Done

| What | How it was checked |
|---|---|
| Engine, build, test kit | `node build.mjs`: 473 assets, 21.9 MB |
| Behaviour of all four kinds of figure | runs without errors in the test room (chapter 0 of a `--dev` build); chapter 1 uses only the officer and the neighbour |
| Chapter 1 | `node test/play.mjs 1` plays it on foot with the real controls. `node test/monkey.mjs 1` plays it badly from all six checkpoints: no error, nobody stuck |
| Chapter 2, first two scenes | `node test/monkey.mjs 2`: no error at either checkpoint. No walking test yet (`test/play/2.mjs` is missing) |
| Menus | photographed at 1280×720 and as a phone held sideways |
| Opens by double click, and in a locked-down frame that refuses storage | real clicks in both, up to the first spoken line |
| Textures, decals, props, 173 of 173 voice lines | files counted; every city prop looked at |
| Sound: 150 of 150 files, 67 of them made this session | counted against `docs/assets.md`; not listened to |
| Tools to make people (poses, walking, export) | self-check passes, and the officer can be rebuilt from a clean clone |
| The officer: 8 clips, 867 kB | still frames of six clips looked at in the test room |

## Left

The numbers are the tasks in `docs/plan.md`, which holds the decisions for each.

1. **Characters.** The held (blind, starved, wound in cord) and the ear do not exist, so chapter 1's third look through the spyhole shows a plain capsule. The officer is done except for his looks in chapter 1's wardrobe scene: through the slats he is only a black outline, and that moment needs a light on him.
2. **Sound.** Every file exists: 8.91 of 9 MB. A last pass over 16 of them (stings, sirens, swings and others) was stopped midway; what was done is merged.
3. **Chapter 2.** The dark that climbs the stairs, the fifth floor, the key safe, the escape. It also has to provide `landline()` in `src/levels/nightjar.js`, which chapters 3, 4 and 6 need.
4. **Neighbours, units, first-person hands, the player's double.** All capsules or missing. Without the hands the phone is invisible, and so are its timer and countdown.
5. **Chapter 3.**
6. **Chapter 4.**
7. **Chapters 5 and 6**, with all four endings.
8. **The whole game.** `node test/play.mjs` must pass (today it fails for all four endings, as it should). Then a pass for fear and tuning, the final build, the private artifact.

**Nobody has checked**
- What anything sounds like, the mix included. Nobody has listened yet.
- Speed on a real graphics card. Chapter 1 needs 33 to 298 draw calls depending on the view. The plan allows 220.
- Playing by touch. Only the look of the phone screens was checked.
- The last changes of the three agents, which were stopped. Their code was read and the tests pass, but nobody has played chapter 2's new part or looked at pictures of it.
- Engine parts no chapter uses yet: peeling walls, the security camera picture, the pause that does not pause, hanging up, things that change while you look away.
- Publishing. An artifact with a binary data file may not be shareable outside the owner's organisation.

## Key decisions, and why

- **Every asset comes from a script in `tools/`**, none from a download. The people are shaped from MakeHuman's body data, which is public domain (CC0). The README lists the credits.
- **Two builds from one source.** `dist/stay-on-the-line.html` needs no server. `dist/web/` keeps the data in a second file, because an artifact page may be at most 16 MB and the single file is about 30. Publish both files of `dist/web/` together.
- **Tests walk, they do not teleport.** The first walk through chapter 1 found a bed blocking the way to the wardrobe. The test that plays badly found two ways to get stuck for ever that a clean run never meets.
- **If he sees you get into the wardrobe, he takes you.** Before, he stood in front of it for ever.
- **Order.** Character tools before the other people, chapter 2 before chapters 3 to 6. Each task owns its files (table in the plan), so agents do not collide.
- **Agents never push.** They commit in their own worktrees; the main session cherry-picks onto this branch, tests and pushes. No pull request, because nobody asked for one.
- **The plan was not put up for approval**, because the user said to continue and the design was settled.
- **The voices stay as they are** until somebody has listened (last failed attempt below). Subtitles are on by default.

**What to tell an agent**, besides its task from the plan: start with `git reset --hard claude/brave-feynman-tr4oi8 && npm ci`, since a worktree can begin at an older commit. No subagents, no pushing, at most two CPU threads.
Commit at every milestone. Before reporting, rebase onto the branch and run `test/monkey.mjs` for its chapter with four different `--seed` values.

## Files changed this session (since `6e8de6d`)

| Files | What |
|---|---|
| `HANDOFF.md` `docs/plan.md` `README.md` | the first two are new; the README was one line and now describes the finished game |
| `docs/building.md` `docs/assets.md` `docs/handoff.md` `.gitignore` | test helpers explained; the player's double added; now only points here; agent worktrees ignored |
| `test/play.mjs` `test/play/1.mjs` `test/monkey.mjs` | new: the test that walks through, and the one that plays badly |
| `test/kit.mjs` | walk, use, face, next |
| `src/engine/player.js` | the key press that lets you out of a hiding place no longer puts you back in; holding your breath halves your noise |
| `src/engine/{game,materials,models,render,world}.js` | parts of a level that can be hidden, better stairs, fewer draw calls, dying stops running scenes |
| `src/levels/2-stairs.js` `src/levels/index.js` | new: chapter 2 so far |
| `src/engine/ui.js` `src/style.css` | Answer, not Decline, is preselected; menus fit phones; Options fits a 720p screen |
| `src/levels/nightjar.js` `src/levels/1-flat.js` | bed moved; view from the wardrobe; what happens if you hide too late |
| `tools/body.py` `tools/characters.py` | clips and export; the officer |
| `tools/audio_fx.py` `tools/audio_music.py` | the new sounds |
| `tools/setup.sh` | new: rebuilds the Python environments of the asset tools |
| `assets/audio/` (67 new) `assets/char/officer.glb` | made by those scripts |

## Failed attempts

- **Seven agents at once** (earlier session, from its note): used up the 5-hour limit, and all stopped unfinished.
- **Perfecting the officer's coat first** (same): one agent spent everything on it and delivered nothing. Rough versions of everything first, then polish.
- **Better voices** (same): Hugging Face is blocked by the network settings, and adding the repository `thewh1teagle/kokoro-onnx` was refused. Hence the offline speech engines.
- **`git add -A` while agents were running** committed their worktrees (`df88b4e`, undone in `3f70171`). They are ignored now.
- **Putting the player in the middle of the wardrobe**: the eye was inside the coats and the picture was black.
- **Shrinking long background sounds with variable bit rate** (from the agent's note): the files came out too big.
- **Checking the voices with speech recognition.** Words it got wrong: neighbours and units 0 to 37 %, operator 44 %, queue recording 85 %, Leah 96 %, control 107 %. But it is weak on phone and radio sound:
  nine clear lines went from 10 % wrong to 34 % through the phone effect and 54 % through the radio effect. So it proves nothing either way. Somebody has to listen.

## Exact next step

All agents are stopped and everything they had is on this branch. Nothing is left anywhere else.

```sh
git checkout claude/brave-feynman-tr4oi8 && npm ci
node build.mjs --dev && node test/play.mjs 1 && node test/monkey.mjs 2      # must all say ok
```

**Go on with chapter 2 in `src/levels/2-stairs.js`.** `git show -s c21924c` has the layout with coordinates, how the endless stairs work, and what comes next. In this order:

1. The fifth lap: the dark climbs the stairs, and landing 1 becomes the fifth floor.
2. The fifth floor, with `landline()`, the key safe and the four-minute countdown.
3. The escape down to the gate, then `g.goto(3)` and `test/play/2.mjs`.

A second agent can make the held and the ear (task 1) at the same time. Chapter 2 needs the held in flat 54. The tools for that:

```sh
sh tools/setup.sh /tmp/tc                         # about a minute, 1.7 GB
MPFB_DATA=/tmp/tc/anny/anny/data/mpfb2 /tmp/tc/bl/bin/python tools/characters.py officer      # rebuilds him, one to two minutes
```

`G.goto(0, 'held')` in a `--dev` build shows a figure in an empty room; `docs/building.md` explains how to take pictures.
