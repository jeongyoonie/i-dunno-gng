# Handoff: where the build stands (26 Dec 2026)

The request: a story horror game in the style of Cry of Fear, Silent Hill and Manhunt, built with subagents, frightening enough for
veteran players. Read `docs/design.md`, `docs/building.md`, `docs/assets.md`, then `src/levels/1-flat.js`.

**Done**
- Engine (`src/engine`), actors (`src/actors`, tried in `test/lab.js`), build (`node build.mjs --dev`), headless test kit (`test/kit.mjs`).
- Chapter 1 is written; its scenes were played through in the test kit with stand-in props, before the real ones existed.
- Textures, decals, home props, city props, and a voice file for every line in `src/story/lines.js`.

**Not done**
- Characters: only started (`tools/body.py`, `tools/characters.py`). No `assets/char/*.glb` yet, so monsters appear as capsules.
- Sound: about 80 files exist. Missing: weapons, tellies, lights, pipes, radio, keypad, lift, stings, sirens, `peel` and others in
  `docs/assets.md`; also `amb_other`, `mus_dread`, `mus_chase`. The music agent wanted another pass on whistles, drips, dawn and office beds.
- City props: contact sheets rendered but not looked at. New props not yet seen in the game. Nobody has listened to any audio.
- Chapters 2 to 6, a full playthrough test of all endings, a fear and tuning pass, README, final single-file build, private artifact.

**Facts**
- Seven subagents at once used up the 5-hour usage limit. All seven stopped unfinished.
- Agents' scripts were scanned for network and process calls: only ffmpeg, the offline speech engines and Node.
- Hugging Face is blocked by the network settings, so voices use offline engines. Adding the `thewh1teagle/kokoro-onnx` repository was denied.
- Asset tools lived in a scratch folder that does not travel: Python environments with `bpy` 5.3.1 (Blender), and numpy, scipy, numba,
  soundfile, pyworld and `setuptools<81` (audio), plus the CC0 body data from the `anny` wheel (`MPFB_DATA` points to it).
