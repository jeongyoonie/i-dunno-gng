// Every checkpoint of every chapter, started from cold, then somebody leaning on the keyboard. Nothing may throw, lose the player or leave them stuck.
//   node test/monkey.mjs [chapter …] [--secs=120] [--seed=1]
import { readFileSync, readdirSync } from 'node:fs';
import { open } from './kit.mjs';

const dir = new URL('../src/levels/', import.meta.url).pathname, args = process.argv.slice(2), opt = (k, d) => Number(args.find(a => a.startsWith(`--${k}=`))?.split('=')[1] ?? d);
const only = args.filter(a => /^\d$/.test(a)), secs = opt('secs', 120), seed = opt('seed', 1);
const files = readdirSync(dir).filter(f => /^\d-/.test(f) && (!only.length || only.includes(f[0])));
const marks = f => [...new Set(['start', ...[...readFileSync(dir + f, 'utf8').matchAll(/(?:checkpoint\(|cp: |cp === )'(\w+)'/g)].map(m => m[1])])];

// In the page: play badly until the time is up or the call ends.
function lean([seed, secs]) {
  Math.random = () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const { input: I, player: p, view: { cam } } = G, any = a => a[Math.floor(Math.random() * a.length)];
  const keys = ['KeyW', 'KeyW', 'KeyW', 'KeyW', 'KeyA', 'KeyS', 'KeyD', 'ShiftLeft', 'KeyC', 'KeyQ', 'Space', 'KeyE', 'KeyE', 'KeyE', 'KeyF', 'Mouse0', 'KeyH', 'Digit1', 'Digit2', 'Digit3'];
  let t = 0, next = 0, turn = 0, tilt = 0, most = 0;
  for (; t < secs && !G.over; t += 1 / 30) {
    if (t >= next) {
      next = t + 0.2 + Math.random() * 1.6;
      I.down.clear();
      for (let n = Math.floor(Math.random() * 4); n > 0; n--) { const k = any(keys); I.edge.add(k); I.down.add(k); }
      turn = Math.random() < 0.4 ? (Math.random() - 0.5) * 90 : 0; tilt = (Math.random() - 0.5) * 12 - p.pitch * -4;
      if (I.enabled && Math.random() < 0.02) { G.pause(); G.unpause(); }
    }
    I.dx += turn; I.dy += tilt;
    G.tick(1 / 30);
    if (![...p.pos.toArray(), p.yaw, p.pitch, ...cam.position.toArray()].every(Number.isFinite)) throw new Error('the player is nowhere, after ' + t.toFixed(1) + ' s');
    most = Math.max(most, G.tasks.length);
  }
  I.down.clear();
  return { t, most };
}

// In the page: hands off, then do what the scene could be waiting for, and try to walk. Can they still play?
function alive() {
  const { input: I, player: p } = G, go = (k, s) => { I.edge.add(k); I.down.add(k); for (let t = 0; t < s && !G.over; t += 1 / 30) G.tick(1 / 30); I.down.delete(k); };
  for (let t = 0; t < 60 && !G.over; t += 1) {
    document.querySelectorAll('#who').forEach(i => { i.value = 'Sam'; });
    [...document.querySelectorAll('#ui button')].find(b => b.offsetParent)?.click();
    if (G.asking) go('Digit1', 0.3);
    if (p.hidden) { go('Space', 4); go('KeyE', 0.7); }
    const from = p.pos.clone();
    for (const k of ['KeyW', 'KeyD', 'KeyS', 'KeyA']) { go(k, 0.5); if (p.pos.distanceTo(from) > 0.3) return true; }
  }
  return G.over;
}

let failed = 0;
await Promise.all(files.map(async f => {
  const n = +f[0], h = await open({ width: 320, height: 180, lines: 90 });
  await h.js(n => { G.chapters[n + 1] ??= G.chapters[0]; }, n);
  for (const cp of marks(f)) {
    const told = [];
    try {
      let left = secs, most = 0, deaths = 0;
      await h.go(n, cp, { flags: { hammer: n > 2, leah: n > 2 }, stats: { units: n > 4 ? 1 : 0, deaths: 0 } });
      while (left > 0) {
        const r = await h.js(lean, [seed * 1000 + left, left]);
        left -= r.t; most = Math.max(most, r.most);
        if (!await h.js(() => G.over)) break;
        const s = await h.js(() => ({ dead: !!document.querySelector('#ui .over') && G.save?.chapter, ended: !G.save }));
        if (s.ended) { told.push('the game ended'); break; }
        await h.page.waitForFunction(() => !G.over || document.querySelector('#ui .over'), null, { timeout: 20000 });
        if (await h.js(() => G.chapter) !== n) { told.push('left the chapter'); break; }
        if (++deaths > 20) { told.push('stopped at 20 deaths'); break; }
        await h.js(() => G.resume());
      }
      if (!told.length && !await h.js(alive)) throw new Error('stuck: 60 s of trying and the player cannot move, at ' + await h.js(() => G.player.pos.toArray().map(v => v.toFixed(2)).join(' ') + (G.player.frozen ? ', frozen' : '') + (G.player.hidden ? ', hidden' : '')));
      if (h.bad.length) throw new Error(h.bad.splice(0).join('\n'));
      if (most > 200) throw new Error(most + ' scenes running at once');
      console.log(`ok    ${n} ${cp}  ${deaths} deaths, at most ${most} scenes${told.map(t => ', ' + t).join('')}`);
    } catch (e) { failed++; console.log(`FAIL  ${n} ${cp}: ${e.message}\n      seen in ${await h.shot(`monkey_${n}_${cp}`)}`); h.bad.length = 0; }
  }
  await h.close();
}));
process.exit(failed ? 1 : 0);
