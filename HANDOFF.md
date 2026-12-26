# Handoff

State on 26 December 2026, 09:18 UTC, branch `claude/brave-feynman-tr4oi8`. Checked against the files and by running the tests, except where it says otherwise.
**Contains spoilers.** The whole story is in `docs/design.md`.

## Goal

Finish **Stay on the Line**: a first-person story horror game in the browser, 45 to 60 minutes, six chapters, four endings, frightening enough for people who have finished
Cry of Fear, Silent Hill and Manhunt. One HTML file, plus a private artifact. The user wants two or three subagents at a time, more only if a task really needs it.

**Today chapter 1 of 6 is complete, and chapter 2 is written from start to end.** Its second half, from the phone call on, has been walked with the real controls. The first half has not.

## Done

| What | How it was checked |
|---|---|
| Engine, build, test kit | `node build.mjs --dev`: 475 assets, 23.0 MB |
| Behaviour of all four kinds of figure | runs without errors in the test room (chapter 0 of a `--dev` build); chapter 1 uses only the officer and the neighbour |
| Chapter 1 | `node test/play.mjs 1` plays it on foot with the real controls. `node test/monkey.mjs 1` plays it badly from all six checkpoints: no error, nobody stuck |
| Chapter 2, all scenes written | `node test/play.mjs 2` walks it from the phone call in flat 52 down through the gate. `node test/monkey.mjs 2 --secs=60`: ok at all six checkpoints. Looked at in pictures: the corridor, flats 52, 54 and 56, the laundry, the cupboard, the shadow on the wall, the fight, the gate |
| The held (11 clips) and the ear | made by a subagent. Its code was searched for anything suspicious, not read line by line. The held looked at behind the curtain and in the fight; the ear and most of the clips not looked at |
| Menus | photographed at 1280×720 and as a phone held sideways |
| Opens by double click, and in a locked-down frame that refuses storage | real clicks in both, up to the first spoken line |
| Textures, decals, props, 173 of 173 voice lines | files counted; every city prop looked at |
| Sound: 150 of 150 files | counted against `docs/assets.md`; not listened to |
| Tools to make people (poses, walking, export) | self-check passes, and the officer can be rebuilt from a clean clone |
| The officer: 8 clips, 867 kB | still frames of six clips looked at in the test room |

## Left

The numbers are the tasks in `docs/plan.md`, which holds the decisions for each.

1. **Characters.** The officer needs a light on him in chapter 1's wardrobe scene: through the slats he is only a black outline. The held's last changes (darker, longer handset) were stopped midway: the model works, whether it is finished is open.
2. **Sound.** Every file exists: 8.91 of 9 MB. A last pass over 16 of them (stings, sirens, swings and others) was stopped midway; what was done is merged.
3. **Chapter 2.** Walk the first half, look at the scenes nobody has seen, tune it. See the next step.
4. **Neighbours, units, first-person hands, the player's double.** All capsules or missing. Without the hands the phone is invisible, and so are its timer and countdown.
5. **Chapter 3.**
6. **Chapter 4.**
7. **Chapters 5 and 6**, with all four endings.
8. **The whole game.** `node test/play.mjs` must pass (today it fails for all four endings, as it should). Then a pass for fear and tuning, the final build, the private artifact.

**Nobody has checked**
- What anything sounds like, the mix included. Nobody has listened yet.
- Speed on a real graphics card. The plan allows 220 draw calls. Chapter 1's hall now needs 203 (274 before), the fifth floor's corridor about 215. Over the limit, but measured with every door forced open: the landing 254, flat 54 321, flat 52 351.
- Playing by touch. Only the look of the phone screens was checked.
- Engine parts no chapter uses yet: the security camera picture, the pause that does not pause, hanging up.
- Publishing. An artifact with a binary data file may not be shareable outside the owner's organisation.

## Key decisions, and why

- **Every asset comes from a script in `tools/`**, none from a download. The people are shaped from MakeHuman's body data, which is public domain (CC0). The README lists the credits.
- **Two builds from one source.** `dist/stay-on-the-line.html` needs no server. `dist/web/` keeps the data in a second file, because an artifact page may be at most 16 MB and the single file is about 30. Publish both files of `dist/web/` together.
- **Tests walk, they do not teleport.** The first walk through chapter 1 found a bed blocking the way to the wardrobe. The test that plays badly found two ways to get stuck for ever that a clean run never meets.
- **If he sees you get into the wardrobe, he takes you.** Before, he stood in front of it for ever.
- **Order.** Character tools before the other people, chapter 2 before chapters 3 to 6. Each task owns its files (table in the plan), so agents do not collide.
- **Agents never push.** They commit in their own worktrees; the main session cherry-picks onto this branch, tests and pushes. No pull request, because nobody asked for one.
- **The plan was not put up for approval**, because the user said to continue and the design was settled.
- **Chapter 2 has a silent checkpoint `dark`** that the plan does not list. Without it, dying in the dark costs five laps of the stairs.
- **The held in flat 54 hears nothing until you are in its bathroom.** Otherwise it hears you through the wall when you first walk past, before you have a weapon.
- **The voices stay as they are** until somebody has listened (last failed attempt below). Subtitles are on by default.

**What to tell an agent**, besides its task from the plan: start with `git reset --hard claude/brave-feynman-tr4oi8 && npm ci`, since a worktree can begin at an older commit. No subagents, no pushing, at most two CPU threads.
Commit at every milestone. Before reporting, rebase onto the branch and run `test/monkey.mjs` for its chapter with four different `--seed` values.

## Files changed this session (since `42b2994`)

| Files | What |
|---|---|
| `src/levels/2-stairs.js` | the dark, the fifth floor, the countdown, his visit, the peel, the gate |
| `src/levels/nightjar.js` | `landline()`, `wardrobe()`; clocks had no dial, so nobody could read 3:17 |
| `src/engine/world.js` | one path map per storey, holes with a brick jamb, about half the draw calls |
| `src/engine/{game,player}.js` | a chapter that does not exist leads to the title; things that are not flesh can be hit |
| `test/play/2.mjs` | new: walks the second half of chapter 2 |
| `test/kit.mjs` `test/monkey.mjs` | `walk(x, z, {straight: true})`; finds checkpoints given as `cp: 'name'` |
| `assets/char/{held,ear}.glb` `tools/{body,characters}.py` `src/actors/held.js` | the held and the ear |

## Failed attempts

- **Reading all of `src/engine` and `src/actors`** (about 146 kB) filled the context, and it had to be compressed again and again. Search them instead.
- **One subagent beside the main session** still used up the 5-hour limit on 26 December, at about 09:00 UTC.
- **Seven agents at once** (earlier session, from its note): used up the 5-hour limit, and all stopped unfinished.
- **Perfecting the officer's coat first** (same): one agent spent everything on it and delivered nothing. Rough versions of everything first, then polish.
- **Better voices** (same): Hugging Face is blocked by the network settings, and adding the repository `thewh1teagle/kokoro-onnx` was refused. Hence the offline speech engines.
- **`git add -A` while agents were running** committed their worktrees (`df88b4e`, undone in `3f70171`). They are ignored now.
- **Putting the player in the middle of the wardrobe**: the eye was inside the coats and the picture was black.
- **Shrinking long background sounds with variable bit rate** (from the agent's note): the files came out too big.
- **Checking the voices with speech recognition.** Words it got wrong: neighbours and units 0 to 37 %, operator 44 %, queue recording 85 %, Leah 96 %, control 107 %. But it is weak on phone and radio sound:
  nine clear lines went from 10 % wrong to 34 % through the phone effect and 54 % through the radio effect. So it proves nothing either way. Somebody has to listen.

## Exact next step

Everything is on this branch. Nothing is left anywhere else, no agent is running.

**Read only** this section, `test/play/2.mjs`, `docs/building.md` from “Trying it” on, and `src/levels/2-stairs.js`.

```sh
git checkout claude/brave-feynman-tr4oi8 && npm ci && node build.mjs --dev
node test/play.mjs 1 & node test/play.mjs 2 & node test/monkey.mjs 2 --secs=60 & wait      # must all say ok
```

**1. Give `test/play/2.mjs` its first half, and repair what the walk finds.** It begins at the phone call today. The second half had four bugs that the monkey never noticed, so expect some here. `F` = −2.8 is the fifth floor's height.

- Ninth floor: open the door at (0.6, −22.08). A lap of the stairs, with `{straight: true}`: (−0.5, −23.2) (−0.5, −26.4) (1.7, −26.4) (1.7, −23.2). Reply once after lap 3. Go on until `G.save.cp === 'dark'`.
- The dark: the same way back **up** one storey, until `G.save.cp === 'five'`.
- Open (0.6, −22.08), try the padlock at (0.6, −0.08), then flat 54 at (1.63, −12), its bathroom door at (3, −10.92).
- Crouch, “Draw the curtain” (hold), hold your breath, straight to (3.6, −9.1) and through the hole to (3.6, −7.9). The path finder does not know the hole.
- Flat 52: “Take the hammer”, “Answer the phone”. From there the test goes on as it is, without its own `h.go`.

**2. Look at what nobody has seen** (`node test/play.mjs 2 --shots`, then `python3 test/tile.py sheet 2_door 2_peel`):

- **His arrival in the peel, the chapter's one loud scare.** In `2_door`, 0.3 s after his door bursts open, he is not in the picture. See `peel()`. He waits 0.55 s in the doorway, because without that he caught everybody who ran straight on. Keep that fair.
- The dark, the hanging receivers, his knock at zero, him behind the glass of the landing door, the neighbours at 51 and 53.
- The inside of the open key safe: a dark box sticks out of its door.
- In chapter 1 the ear (`node test/play.mjs 1 --shots`, picture `1_spyhole_3`).

**3. Then** `node test/monkey.mjs 1` and `2` with `--seed=1` to `4`, commit, push. Chapter 2 is done.

After that comes task 4 of the plan (neighbours, units, hands). The character tools:

```sh
sh tools/setup.sh /tmp/tc                         # about a minute, 1.7 GB
MPFB_DATA=/tmp/tc/anny/anny/data/mpfb2 /tmp/tc/bl/bin/python tools/characters.py held      # rebuilds it
```
