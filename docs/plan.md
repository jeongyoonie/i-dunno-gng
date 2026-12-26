# Stay on the Line — finishing plan

> For agents: one task each, in your own worktree. `docs/design.md` is the spec and wins every argument. **It is the whole story: spoilers.**

**Goal:** the game in `docs/design.md`, playable from the first ring to all four endings, frightening to people who have played everything.

**Architecture:** engine, actors and chapter 1 exist. Chapters are one file each, generators telling the story in a place (`docs/building.md`).
Assets come out of scripts in `tools/`. Tests drive the built game in headless Chromium (`test/kit.mjs`).

**Spec:** `docs/design.md` (story, fear, look), `docs/building.md` (how a chapter is written), `docs/assets.md` (names and sizes of everything).

## Global Constraints

- Use the line ids in `src/story/lines.js`; add none, change none. Never rename an asset. No new npm dependency, nothing fetched at run time.
- Code like `src/levels/1-flat.js`: short, flat, few comments, no abstraction for one use, no option nobody asked for. Fix engine bugs in the engine, once, and say so in the report.
- At most four loud scares in the game: chapter 2 one, 3 one, 5 one, 6 one. 1 and 4 none. A scare must have a set-up the player could have noticed, and silence before it.
- Nothing explains the twist before chapter 5. The officer's lips move with the operator's voice; never remark on it.
- Never nude. No real force, service or company named. Only hi-vis yellow (him) and blue (help) are saturated.
- Nothing may softlock: walking off, dying, pausing, doing it backwards, standing still for minutes. The operator, a sound or a light points the way within 20 s.
- In view: ≤ 200 000 triangles, ≤ 220 draw calls. No allocation per frame in loops over hundreds of things. `h.bad` empty.
- Look at your pictures: every room from where the player stands, light on and off, every scare at the moment it happens.
- Commit early and often on your worktree's branch (work that is not committed is lost when the machine goes). Never push. End commit messages with the two trailer lines you were given.

## Review Focus

1. Player quits mid-scene and redials: every `g.checkpoint(id)` must have an `L.start(id)` that rebuilds the world for it, hammer and doors included.
2. Player stands still, or walks the wrong way, for two minutes: the scene waits or nags, and never plays on without them.
3. Player hides, crouches, covers the phone or holds their breath at a moment the scene did not expect (say, while a door opens): no stuck camera, no stuck input.
4. Player on touch or without pointer lock: every prompt works with E alone, or a thumb button.
5. Player dies during a scripted scene: the scene stops, sounds stop, redial works, and `g.stats.units` is what it was at the checkpoint.

## Who owns what

| Task | Owns | After |
|---|---|---|
| 1 Officer, held, ear; the character pipeline | `tools/body.py` `tools/characters.py` `assets/char/{officer,held,ear}.glb` `src/actors/{actor,officer,held}.js` | – |
| 2 Sound | `tools/audio_*.py` `assets/audio/` | – |
| 3 Chapter 2 | `src/levels/2-stairs.js` `src/levels/nightjar.js` `test/play/2.mjs` | – |
| 4 Neighbours, units, hands, you | `tools/people.py` `assets/char/{neighbour_*,unit_*,hands,you}.glb` `src/actors/{neighbour,unit}.js` | 1's pipeline |
| 5 Chapter 3 | `src/levels/3-estate.js` `test/play/3.mjs` | – |
| 6 Chapter 4 | `src/levels/4-carpark.js` `test/play/4.mjs` | – |
| 7 Chapters 5 and 6 | `src/levels/{5-control,6-door,desk}.js` `test/play/{5,6}.mjs` | – |
| 8 Whole game: playthroughs, fear pass, tuning, README, final build | everything | all |

`src/levels/index.js` gets one line per chapter; conflicts there are the controller's to settle.

**Playing a chapter through.** `test/play/N.mjs` is `export default async (h, o) => {…}`: from the chapter's first frame to the moment the game leaves it, on foot
(`h.walk`, `h.use`, `h.reply`, keys), through the scenes as a player meets them. `node test/play.mjs N` runs one, `node test/play.mjs` all of them. No teleporting past anything that can go wrong.
`o.shots`: also save the pictures. See `test/play/1.mjs`.

---

### Task 1: The officer, the held, the ear, and a way to make people

**Files:** `tools/body.py`, `tools/characters.py`, `assets/char/{officer,held,ear}.glb`; gait only in `src/actors/{actor,officer,held}.js`.

**Produces** (task 4 builds on it, so commit it first, as soon as one figure walks): in `tools/body.py`, a small clip kit (keyed poses on the
`game_engine` rig, with foot planting so nothing slides, sampled at 30 fps) and `export(name, parts, clips, morphs)` → `assets/char/<name>.glb` as the contract in `docs/assets.md` says
(clip and morph names, bones `head` and `hand_r`, material `reflective`, textures inside as WebP or JPEG, feet on y = 0, facing +Z, ≤ 1.3 MB).

- [ ] Breadth first. All three figures, clothed, textured, every clip, in the game (`G.goto(0, 'officer')`), committed, before polishing any. The last attempt spent everything on one coat. If the cloth simulation fights back, model the folds.
- [ ] The officer is the best thing in the game: 2.2 m, the head laid flat on the right shoulder as if an ear were pressed to a door that is not there, eyes shut, that cheek and ear worn smooth, soaked yellow coat with reflective bands, blank patch on the back, right knuckles worn to bone. `snap` is the tell: the head comes up in under 0.2 s and stays dead still.
- [ ] Gaits match what the code does: officer `walk` 0.85 m/s, `stalk` 3.65 m/s (long steps, about 1.15 m, arms dead still); held `walk` 1.15, `charge` 2.5. Let `Actor.go` set the clip's rate from its speed so feet never slide, and `stride` follow the clip so footsteps land with the feet.
- [ ] `knock`: the three blows land with the three knocks in `assets/audio/knock_hard.mp3`, whose sound starts 0.45 s into the clip.
- [ ] The ear fills the lens in chapter 1's third look (`h.go(1, 'spyhole')`): it must read as an ear, wet, pressed, wrong, within half a second and through grain.
- [ ] Judge everything in the game's own light at 360 lines: phone light at 2, 5 and 10 m, silhouette against a lit doorway, face at arm's length during `grab`.

### Task 2: Sound

**Files:** `tools/audio_fx.py`, `tools/audio_music.py`, `assets/audio/*.mp3`.

- [ ] Every name in `docs/assets.md` § Sound exists. Missing today: above_steps amb_other beacon body_fall bottle buzz_light buzzer cat clock cord_tight dog_far drip_1 drip_2 fridge glass hit_flesh_1 hit_flesh_2 hit_wall keypad keypad_no keypad_ok lift_ding lift_doors lift_move light_flick light_pop mus_chase mus_dread nb_shift of_coat of_step_3 of_step_4 peel pipe_1 pipe_2 power_down power_up radio_blip radio_noise rings_many shutter siren_far siren_melt step_carpet_3 step_carpet_4 step_concrete_4 step_grass_3 step_grass_4 step_lino_4 step_metal_4 step_wet_4 sting_low sting_near sting_reverse sting_scrape stomp sub_drop swing_1 swing_2 swing_creak telly_1 telly_2 telly_3 telly_static torch_drop washer whispers.
- [ ] Breadth first, in this order: the ones chapters lean on (buzz_light, telly_*, siren_melt, peel, sting_*, sub_drop, of_coat, pipe_*, light_pop, rings_many, mus_dread, mus_chase, amb_other), then the rest. Commit every dozen.
- [ ] Then a second pass on `amb_dawn` and `amb_office`, and on any whistle or drip in the ambiences that sounds synthetic on analysis (a pure partial that never moves, a drip that repeats exactly).
- [ ] Nobody can listen here, so prove it: spectrograms you look at, loudness against the table at the top of the script, loop seams, onsets of the three knocks evenly human, no clipping. `mus_hold` is heard under everything: leave the tune alone.
- [ ] 9 MB in all for `assets/audio/`.

### Task 3: Chapter 2, “Stay where you are”

**Files:** `src/levels/2-stairs.js` (exports `stairs`), additions to `src/levels/nightjar.js`, `src/levels/index.js`, `test/play/2.mjs`.

**Produces:** in `nightjar.js`, `landline(L, tel, {say, cp, after})`, where `tel` is a live `landline` prop: a telephone that rings (`ring_land`) until answered with E, checkpoints, sets `g.flags.leah`, plays Leah, and hangs up. Chapters 3, 4 and 6 use it.

Checkpoints: `start` `stairs` `five` `hammer` `keys` (the peel). `new Level(g, {peels: true})` from the start.

- [x] **Ninth floor.** `corridor9(L, {live: false})`: a telly behind each door, low; each is turned up as you draw level, and stays up. 94 is behind you.
- [x] **Stairs.** Dogleg round an open well you can look down. Landings signed 9, 8, 7, then 7 for ever: identical storeys, and the player is moved up one storey (2.8 m, same x, z, view) while on the flight, in fog thick enough that nothing visible changes. Each pass one thing is wrong, in the design's order. On the fifth, the lamps go out from the bottom up with the hold music climbing in the dark; the dark reaches you in about 25 s and is death (a held, unseen). Going up a storey from there is the way out: the sign says 5.
- [x] **Fifth floor.** The stairs go on down behind a locked gate. Corridor, flats 52, 54, 56, laundry, caretaker's cupboard at the far end (padlocked: it breaks if you hit it). 52's front door is locked. 54 is open: hold music from its bathroom, one of the held behind the curtain, and behind it a hole through to 52's bathroom. So the first meeting is without a weapon: quiet, breath held, past it. In 52: the hammer, `statement52`, and the landline rings (Leah, and it is loud). 52 unlocks from inside. 56: painkillers, somewhere to hide. Then “I've found you a unit”, and `eta(g, 4, …)`.
- [x] **At zero**, wherever you are, three knocks on the nearest shut door and *"That'll be them. You can open the door."* Opening it is death. Not opening it: after 20–30 s he lets himself in and does his `rounds`; from then on he is on the floor.
- [x] **The safe:** three wheels, E turns the one you look at, 3-1-7. `complaints` hangs beside it. Clocks (`clock()`) in every room.
- [x] **The peel**, on taking the keys: `siren_melt`, `U.shift` over 9 s from the far end, receivers off their hooks, he comes out of a door without knocking. The chapter's one loud scare is his arrival. Run the corridor to the gate; hold E for 3 s with the key slipping; down, and out.

### Task 4: Neighbours, units, hands, you

**Files:** `tools/people.py`, `assets/char/{neighbour_a,neighbour_b,neighbour_c,unit_para,unit_pc,hands,you}.glb`, gait in `src/actors/{neighbour,unit}.js`.

- [ ] As `docs/assets.md`. `hands` first: it is on screen for the whole game. The phone's screen quad must be readable and must not cover the middle of the picture.
- [ ] `you.glb` (new): the player from outside, only ever seen on a security camera, as a shadow, and at the end: dark hoodie, hood down, jeans, any adult. Clips `stand` (phone in the left hand, looking down at it) and `sit`.
- [ ] Neighbours: faces smooth as a thumb. Units: ordinary, tired, kind. That is what makes it unbearable.

### Task 5: Chapter 3, “Help is on its way”

**Files:** `src/levels/3-estate.js` (exports `estate`), `src/levels/index.js`, `test/play/3.mjs`. Checkpoints: `start` `box` `garages` `underpass`.

- [ ] **Out of the gate**, fog you can see 9 m in, sodium lamps as smudges, the control room's red light above it all to the north, always visible: it is the compass. Look back once: every window of the tower is lit with someone in it. Nothing remarks on it.
- [ ] **The phone box** rings (`landline`). Afterwards, when you next look back at it from a distance, there is a queue: three of the held, evenly spaced, waiting.
- [ ] **Playground, garages.** Three or four held in the fog, found by ear; a swing moving. The underpass is chained. Garage 12: cutters at the back, `garage` note; the door comes down behind you (the chapter's loud scare), the music starts inside. Out: lift the door, hold E 4 s, loud; or deal with it.
- [ ] **The underpass.** 40 m, one way. The lamps come on behind you; `v.heroes[0]` throws your shadow (a body that casts but is not drawn: `colorWrite`/`depthWrite` off) down the tunnel. Then a second shadow stands up next to it, taller, head on one side, keeping pace. Turn round: empty tunnel, wet footprints that stop at your heels, *"I asked you not to do that."* The turn is counted, never punished with death.

### Task 6: Chapter 4, “Keep pressure on”

**Files:** `src/levels/4-carpark.js` (exports `carpark`), `src/levels/index.js`, `test/play/4.mjs`. Checkpoints: `start` `booth` `arena` `one` `two` `exit`.

- [ ] **Vehicles**, doors open, blue lights turning, no sound at all. The ambulance's cab holds a staff pass and the `ambulance` terminal, for whoever looks.
- [ ] **The booth.** `booth_desk` with six live cameras (`v.feed`, one screen redrawn per tick, 160×120). The door code is painted on a wall that only a camera sees: 1711. Camera 5 is this booth, and you (`you.glb`) from behind; next time it is looked at, he stands behind you; nearer each time; turn round and nobody is there.
- [ ] **The arena.** Three `Unit`s; the two nearest get the hero lamps. `u.open()` and hold (left mouse or E): cord, `choke`, `op_4_count`, ten seconds. Letting go early lets them live, and they have seen you. For one line of one count `g.flags.slip` puts the player's name on the caption. Then his radio (`ctl_*`), the light on the phone, `g.stats.units++`, his job sheet to read. The way out needs a pass: the lie is only ever a lie. 0, 1, 2 or 3.
- [ ] `L.caught`: a hand on the arm, `u_caught`, then `op_4_caught` and back to the checkpoint. It is not a death and is not counted as one.
- [ ] **Stairwell phone**, Leah (`le_4_phone`), out.

### Task 7: Chapters 5 and 6

**Files:** `src/levels/5-control.js` (exports `control`), `src/levels/6-door.js` (exports `door`), `src/levels/desk.js` (the desk, its screen, sitting down at it: both use it), `src/levels/index.js`, `test/play/5.mjs`, `test/play/6.mjs`.
Checkpoints: 5 `start` `queue` `desk` `log`; 6 `start` `flat` `lastcall`.

- [ ] As the design, line for line; it is precise about these two. The replies the player presses in chapter 5 are the `op_c_*` lines, heard in the operator's own voice, exactly as in chapters 1 and 2.
- [ ] Fourteen held in view at once must stay inside the budget: `queue: true`, no shadows on the far ones, a few tunes and not fourteen.
- [ ] *"Is that them?"* waits for ever. HANG UP is one reply. The log names the player, and lists what they did in chapter 4.
- [ ] `g.falsePause`: the first Esc after the phones start does not pause. He walks into the frame behind the menu.
- [ ] Chapter 6's three ways out of the hall, the last call, and both of its endings; then `g.finish(id, by)`. In the last call nothing may hurt the player, and HANG UP is on screen the whole time.
- [ ] `test/play/6.mjs` takes `o.ending`: `unit31` `nfa` `stay` `caller`.

### Task 8: The whole game

- [ ] `node test/play.mjs` passes for all four endings from the first ring.
- [ ] Fear pass: play it as someone who has finished Cry of Fear three times. For each scene write down when they stop being afraid, and fix that.
- [ ] README (what it is, how to build, how to play; no spoilers), `docs/handoff.md` brought up to date, final build, private artifact.
