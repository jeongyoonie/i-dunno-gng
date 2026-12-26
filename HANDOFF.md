# Handoff

State on 26 December 2026, 10:29 UTC, branch `claude/brave-feynman-tr4oi8`. Checked against the files and by running the tests, except where it says otherwise.
**Contains spoilers.** The whole story is in `docs/design.md`.

## Goal

Finish **Stay on the Line**: a first-person story horror game in the browser, 45 to 60 minutes, six chapters, four endings, frightening enough for people who have finished
Cry of Fear, Silent Hill and Manhunt. One HTML file, plus a private artifact. The user wants two or three subagents at a time, more only if a task really needs it.

**Today chapters 1 to 3 of 6 are complete**, with everybody in them modelled, and your own hands.

## Done

| What | How it was checked |
|---|---|
| Engine, build, test kit | `node build.mjs --dev`: 482 assets, 26.5 MB |
| Behaviour of all four kinds of figure | runs without errors in the test room (chapter 0 of a `--dev` build); chapter 1 uses only the officer and the neighbour |
| Chapter 1 | `node test/play.mjs 1` plays it on foot with the real controls. `node test/monkey.mjs 1` plays it badly from all six checkpoints: no error, nobody stuck |
| Chapter 2 | `node test/play.mjs 2` walks it from the ninth floor down through the gate. `node test/monkey.mjs 1` and `2` with `--seed=1` to `4`: ok at every checkpoint. Every scene looked at in pictures, except the lamps going out one by one in the dark |
| Chapter 3 | `node test/play.mjs 3` walks it from the tower to the far end of the underpass, seven times out of seven. `node test/monkey.mjs 3`, seeds 1 to 4: ok at every checkpoint. Every scene looked at in pictures |
| Hands (phone, hammer, cord), three neighbours, the paramedic, the police officer, the player's double | each photographed in the test room; the player's shadow and the phone in the hand seen in chapter 3. The units' clips were looked at by the agent that made them, not by me |
| The held (11 clips) and the ear | made by a subagent. Its code was searched for anything suspicious, not read line by line. The held looked at behind the curtain and in the fight, the ear in the spyhole; most of the held’s clips not looked at |
| Menus | photographed at 1280×720 and as a phone held sideways |
| Opens by double click, and in a locked-down frame that refuses storage | real clicks in both, up to the first spoken line |
| Textures, decals, props, 173 of 173 voice lines | files counted; every city prop looked at |
| Sound: 150 of 150 files | counted against `docs/assets.md`; not listened to |
| Tools to make people (poses, walking, export) | self-check passes, and the officer can be rebuilt from a clean clone |
| The officer: 8 clips, 867 kB | still frames of six clips looked at in the test room |

## Left

The numbers are the tasks in `docs/plan.md`, which holds the decisions for each.

1. **Characters.** The held's last changes (darker, longer handset) were stopped midway: the model works, whether it is finished is open.
2. **Sound.** Every file exists: 8.91 of 9 MB. A last pass over 16 of them (stings, sirens, swings and others) was stopped midway; what was done is merged.
3. **Chapter 2.** Done. Could be tuned: the hanging receivers go pure white close to the light.
4. **Neighbours, units, hands, the double.** Built and merged; an agent is polishing the last two.
5. **Chapter 3.** Done.
6. **Chapter 4.**
7. **Chapters 5 and 6**, with all four endings.
8. **The whole game.** `node test/play.mjs` must pass (today it fails for all four endings, as it should). Then a pass for fear and tuning, the final build, the private artifact.

**Nobody has checked**
- What anything sounds like, the mix included. Nobody has listened yet.
- Speed on a real graphics card. The plan allows 220 draw calls. Measured twice a second along the play tests, at most: chapter 1 238 (in the wardrobe), chapter 2 373 (flat 52, looking north; the corridor on five 280), chapter 3 242 (outside garage 12). A desktop will not notice; a phone might.
- Playing by touch. Only the look of the phone screens was checked.
- Engine parts no merged chapter uses yet: the security camera picture, the pause that does not pause, hanging up.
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
- **He cannot grab you in the peel until you are past him, or two seconds are over.** So a runner in any lane gets by, a second's fright is survivable, and somebody who only walks is caught.
- **The one below in the stairwell stands two and a half storeys down**, not three and a half: from there the landings hid the head.
- **Chapter 3 has a checkpoint `cutters`** that the plan does not list: without it, dying on the way back from the garages replays the loud scare.
- **The operator's voice carries seven metres.** In the playground it wakes two of the held unless you cover the phone. That is the rule from chapter 1, and it stays.
- **The voices stay as they are** until somebody has listened (last failed attempt below). Subtitles are on by default.

**What to tell an agent**, besides its task from the plan: start with `git fetch origin claude/brave-feynman-tr4oi8 && git reset --hard FETCH_HEAD && npm ci`, since a worktree can begin at an older commit. No subagents, no pushing, at most two CPU threads.
Commit at every milestone. Before reporting, rebase onto the branch and run `test/monkey.mjs` for its chapter with four different `--seed` values.

## Files changed this session (since `7b32048`)

| Files | What |
|---|---|
| `src/levels/2-stairs.js` | the gate on five was invisible but solid, and nobody could get down from eight; the shape behind the glass stood a storey too high; his arrival in the peel; the one below; the safe's lock case |
| `src/actors/actor.js` | a shut door blocks 0.5 m, not 0.6: he could not reach the spot where he knocks, and knocked at his own mat |
| `test/play/2.mjs` `test/kit.mjs` | the first half; `h.use` minds the storey |
| `src/levels/3-estate.js` `test/play/3.mjs` | chapter 3 |
| `assets/char/*` `tools/people.py` `src/engine/player.js` `materials.js` | the people and the hands |
| `src/engine/game.js` | `bed()` turns the background sound back up; chapter 1 had faded it out for good |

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

**Running at 10:29 UTC on 26 December, three subagents in worktrees under `.claude/worktrees/`:** task 4 (polish on the people), task 6 (chapter 4), task 7 (chapters 5 and 6 with the endings). They commit in their worktrees (branches `worktree-agent-…`) and never push. If this session is gone, so are they: `git log` on those branches shows what is there, otherwise start again from the plan, one agent each.

1. When one reports: look at its pictures and its diff, cherry-pick onto this branch, `node build.mjs --dev`, run the play tests of every chapter that exists, push.
2. Then task 8: all four endings with `node test/play.mjs`, the fear pass, README, final build, private artifact (`dist/web/`, both files).

Two or three agents at a time. What to tell them is above, plus what chapter 2 taught: walk it from the first frame, photograph every scare from where the player's eyes are, play every chase as a runner, a walker and somebody who freezes for a second.
