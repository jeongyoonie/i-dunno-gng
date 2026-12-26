# Building a chapter

Read first, in this order: `docs/design.md` (all of it, it is short), `src/story/lines.js` (every word that is spoken or read; **use these ids, add
none**), this file, then `src/levels/1-flat.js` — the worked example. It is one function that builds a place, and a handful of generators that tell
the story in it. Do the same.

## Shape

`src/levels/N-name.js` exports `{ card: '“Title”', clock: '03:08', build(g, cp) }`. `build` returns a `Level` with `L.start = cp => generator` and
`L.space = 'corridor'` (its reverb). `L.build()` is called for you afterwards. Checkpoints are strings: `g.checkpoint('stairs')` at every beat that would
hurt to replay (2–4 minutes apart), and `L.start('stairs')` must put the world into the state that checkpoint had. `g.goto(n)` ends the chapter.
`start` must place the player (`p.put(x, y, z, yaw, pitch)`) and end up with `v.fx.fade` at 0. The screen is black when it is called.

Units are metres and seconds. **x east, z south, y up.** Faces are `'n' 's' 'e' 'w'` (the way a thing looks) and `'u' 'd'`. Player yaw 0 looks north, +90° looks
west. Actor yaw 0 looks south, +90° east (`YAW[face]`). Rooms stand `WALL` = 0.16 apart; put doors in the middle of that gap.

## Scenes

A scene is a generator run with `g.run(gen, L)`. `yield 1.5` waits; `yield () => cond` waits for something; `yield* other()` runs another; `yield g.say(…)`,
`yield actor.go(…)`, `yield actor.play(…, {once: true})` wait for those to finish (call them without `yield` to carry on at once). Code after `yield` runs
once a frame at most. A scene dies with its level.

| | |
|---|---|
| `g.say(id, {at, vol, cut, gap, lp, bus, pan})` | Speak. No `at`: on the phone, queued. `at` ({x,y,z} or a live Vector3): a voice in the world. `cut`: talk over |
| `yield* g.ask(['…', '…'], {time})` | Replies. Returns the index, −1 on timeout |
| `yield* g.wait(cond, [ids], every)` | Wait, nagging |
| `g.todo(key)` / `g.did()` | Set an instruction (key in `TASKS`) / the player obeyed it (both are counted in the review) |
| `g.hear('three knocks')` | Subtitle for a sound. Give one for every sound that matters; now and then, early |
| `g.sting(name, vol)` | A sting in the head. **You may use at most one loud one** (`docs/design.md` §2.5) |
| `g.bed('amb_*', vol, fade)` · `g.run(g.stray([names], lo, hi))` | Ambience · random small sounds round about |
| `g.fade(0‥1, secs, colour)` · `g.tween(obj, key, to, secs)` | |
| `g.die(function* () {…})` | Death, after an optional last sight |
| `g.shot = {at, yaw, pitch, roll, dark}` / `null` | Take the camera (hands vanish). `p.aim = {at, speed}`: turn the player's head. `p.frozen`, `p.look` |
| `g.ui.read('noteKey')` · `g.ui.note1('It’s stuck.')` | Paper · one short line |
| `g.phone` | `.eta` (minutes, `null` hides it, or any string) `.clock` `.signal` `.dead` |
| `g.flags` | Carried between chapters: `hammer`, `leah` (captions say LEAH), `slip` (the operator's caption shows the player's name). `g.stats.units` = stood down |
| `g.scare` | Set every frame to 0‥1 while something is wrong: heartbeat, breathing, hands. Actors already do it |
| `g.quake`, `g.lightHealth`, `g.noLight`, `g.noRun`, `g.onHang` (hold H), `g.falsePause` (a scene to run instead of the first pause) | |

`v = g.view`: `v.fx` (`glitch grain hurt fade expo sat air bloom ao fov lens`), `v.tint`, `v.scene.fog` (`.color .density`), `v.scene.background`, `v.sky.intensity`,
`v.heroes[0|1]` — two shadow-casting spots for the lamp that matters (`position target.position color intensity angle penumbra`, then
`target.updateMatrixWorld()`). `v.feed(camera, renderTarget)` draws a CCTV picture. All of it is reset between chapters.

`a = g.audio`: `a.play(name, {at, vol, rate, loop, pan, bus, ref, lp, delay, fade})` → `{stop(t), set({vol, rate, lp, t}), dead}`; `a.any('step_wet', 4, …)`; `a.silence(t)`;
`a.space('tunnel')`; `a.muffle(hz)`; `a.fadeBus('amb', 0, 1)`. Buses: `sfx amb mus voice phone head`. `ref` = metres at full volume. Walls muffle by themselves.

## Places

`L.room({x0,z0,x1,z1,y,h,wall,floor,ceil,skirt,sides})` a box you stand in · `L.hole({x,z,y,face,w,h,sill,jamb})` · `L.box(tex, x0,y0,z0, x1,y1,z1, {solid, floor})` · `L.ground(tex, x0,z0,x1,z1,{y,surf})` ·
`L.stairs({x0,z0,x1,z1,y0,y1,axis})` · `L.prop(name, x, z, {y,yaw,face,solid,live,scale,tilt})` → `{obj, parts, box}` (**`live: true` if you will ever move it**; `parts.lamp` for the child `x__lamp`) ·
`L.door({x,z,y,face,prop,w,h,hinge,swing,open,locked,num,label,on})` → `.set(0‥1,{speed,quiet})`, `.locked` (`false`, a sentence, or `'never'` = not usable), `.shut = true` keeps actors out ·
`L.decal(name, x,y,z, face, {w,h,rot})` · `L.sign(text, x,y,z, face, {w,h,fg,bg})` · `L.light({x,y,z,color,i,d,kind,on,mesh,buzz})` (`kind`: steady tube dying tv; i ≈ 3–8; only the best six burn at once) ·
`L.use({at,r,label,act,when,hold,once,dist})` · `L.zone([x0,z0,x1,z1], fn, {once,y0,y1})` · `L.hide({at,eye,yaw,range,label,sound,out,enter,leave,stay,tight})` ·
`L.solid(…)` invisible wall · `L.seen(point)` is it on screen? · `L.unseen(point, fn, far)` do it when they are not looking · `L.sees(a,b)` · `L.path(a,b)`.

`new Level(g, {peels: true})`: walls can tear off to the other side. Set `U.shiftAt.value` to where it starts and tween `U.shift.value` 0→1 (about 9 s). `U` is in `render.js`.
`src/levels/nightjar.js` has the ninth floor, Flat 94, `clock()` (always 3:17) and `strip()` lights. Names and sizes of everything else: `docs/assets.md`.

## Who is there

`new Officer(L, {x,z,y,face})`: hears `player.loud`; eyes shut until he does. `.rounds([{x,z,yaw,d?,enter?}])`, `.deaf = true` for scripted scenes, then drive him with `go/turn/play/listen/knock/check/take`.
`eta(g, minutes, arrive)` runs the countdown on the phone. `new Held(L, {x,z,yaw,queue,vol})`, `.watch` 0‥1 = head follows you. `new Neighbour(L, 'a'|'b'|'c', {x,z,yaw,creep,says,scream})`.
`new Unit(L, 'unit_para'|'unit_pc', {route, hero})`; the level supplies `L.caught(unit)`. Every actor: `.go({x,z},{speed,clip})`, `.turn(face|yaw|point)`, `.play(clip,{once,fade,rate})`,
`.says(id)`, `.sound(name)`, `.think(gen)`, `.remove()`, `.pos .yaw .headAt .obj .c.morph(name, v)`. Clips are listed in `docs/assets.md`.

## Trying it

`node build.mjs --dev`, then a script using `test/kit.mjs` (no GPU here, so time moves only when you say): `h.go(chapter, cp)`, `h.run(secs, 'JS that ends it early')`, `h.put(x,y,z,yawDeg,pitchDeg)`,
`h.key('KeyQ', true)`, `h.press('KeyE')`, `h.reply(0)`, `h.js(fn)`, `h.shot('name')` → `.shots/name.png`. On foot, with the real controls: `h.walk(x, z)` (`{straight: true}` where the path finder knows no way: stairs, holes), `h.use(/label/)`, `h.face(x, y, z)`, `h.next(n)`.
`test/play/N.mjs` plays chapter N through that way, as `test/play/1.mjs` does: `node test/play.mjs N --shots`. It fails when anything is out of reach, which is how blocked doorways are found. `node test/monkey.mjs N` starts every checkpoint of chapter N cold and leans on the keyboard for two minutes: nothing may throw or leave the player stuck. `window.G` is the game. `python3 test/tile.py sheet name name…` tiles pictures.
**Look at your pictures.** Every room from where the player stands, light on and off, and every scare at the moment it happens. `h.bad` must be empty.

## What good looks like

- Real places, worn, lit by one thing at a time. Black is most of the picture. Never evenly lit; never empty of a reason to look.
- The player always knows what to do and never why. Nobody is stuck for more than 20 seconds without the operator (or a sound, or a light) pointing the way.
- Every scare has a set-up the player could have noticed. No jump cuts to a face. Silence before; aftermath left alone.
- Things change only while unseen (`L.unseen`), and nothing remarks on it.
- Nothing can softlock: walking off, dying, pausing, doing it backwards, standing still.
- Budgets: 200 000 triangles and 220 draw calls in view (`G.view.r.info.render`), no per-frame allocation in loops over hundreds of things.
- Code like the example's: short, flat, few comments, no abstraction for one use.
