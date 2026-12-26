// Drives the built game in headless Chromium. Time only moves when the test says so.
import { createRequire } from 'node:module';
import { createServer } from 'node:http';
import { readFileSync, mkdirSync, existsSync } from 'node:fs';
const { chromium } = createRequire(import.meta.url)('playwright');

const root = new URL('../dist/web/', import.meta.url).pathname, shots = new URL('../.shots/', import.meta.url).pathname;
const TYPES = { html: 'text/html', bin: 'application/octet-stream' };

export async function open({ width = 960, height = 540, lines = 270 } = {}) {
  const srv = createServer((q, r) => {
    const f = root + (q.url === '/' ? 'index.html' : q.url.slice(1).split('?')[0]);
    if (!existsSync(f)) { r.writeHead(404).end(); return; }
    r.writeHead(200, { 'content-type': TYPES[f.split('.').pop()] ?? 'text/plain' }).end(readFileSync(f));
  });
  await new Promise(r => srv.listen(0, '127.0.0.1', r));
  const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] });
  const page = await browser.newPage({ viewport: { width, height } }), log = [], bad = [];
  page.on('console', m => { const t = `${m.type()}: ${m.text()}`; if (/GPU stall|GL Driver Message/.test(t)) return; log.push(t); if (m.type() === 'error') bad.push(t); });
  page.on('pageerror', e => { log.push('THROWN ' + e.stack); bad.push('THROWN ' + e.stack); });
  await page.goto(`http://127.0.0.1:${srv.address().port}/`);
  await page.waitForFunction(() => window.G || /could not|needs a browser/.test(document.getElementById('load')?.textContent), null, { timeout: 120000 });
  if (!await page.evaluate(() => !!window.G)) throw new Error('did not start: ' + await page.textContent('#load') + '\n' + log.join('\n'));
  await page.evaluate(l => { G.manual = true; G.quick = true; G.settings.lines = l; G.apply(); G.input.lock = () => {}; }, lines);
  await page.evaluate(bot);
  mkdirSync(shots, { recursive: true });
  const h = {
    page, log, bad,
    /** Straight to a checkpoint. extra: flags, stats, name. */
    async go(chapter, cp = 'start', { flags = {}, stats = {}, name = 'Sam' } = {}) {
      await page.evaluate(async a => { G.audio.start(); G.name = a.name; G.flags = a.flags; Object.assign(G.stats, a.stats); await G.goto(a.chapter, a.cp); }, { chapter, cp, flags, stats, name });
    },
    /** Let the game run for this many seconds of its own time, without drawing. until: a string of JS that stops it early. */
    run: (secs, until = 'false', dt = 1 / 30) => page.evaluate(([s, u, d]) => { const f = new Function('return ' + u); for (let t = 0; t < s; t += d) { if (f()) return +t.toFixed(2); G.tick(d); } return f() ? s : -1; }, [secs, until, dt]),
    js: (code, arg) => page.evaluate(code, arg),
    /** Stand somewhere and look. Degrees: yaw 0 = north (−z), 90 = west. */
    put: (x, y, z, yaw = 0, pitch = 0) => page.evaluate(a => { G.player.put(a[0], a[1], a[2], a[3] * Math.PI / 180, a[4] * Math.PI / 180); }, [x, y, z, yaw, pitch]),
    key: (code, on = true) => page.evaluate(([c, o]) => { const I = G.input; if (o) { if (!I.down.has(c)) I.edge.add(c); I.down.add(c); } else I.down.delete(c); }, [code, on]),
    async press(code) { await h.key(code); await h.run(0.07); await h.key(code, false); await h.run(0.04); },
    /** Wait for replies to be offered, then give number n (0, 1, 2). */
    async reply(n = 0, secs = 40) { const t = await h.run(secs, 'G.asking'); if (t < 0) throw new Error('no reply was offered'); await h.run(0.2); await h.press('Digit' + (n + 1)); return t; },
    /** Walk there round the furniture, with the keys. opt: {secs, near, run, crouch, until, straight: no way round, just go}. Throws when there is no way, or it takes too long. */
    walk: (x, z, opt = {}) => page.evaluate(([x, z, o]) => BOT.walk(x, z, o), [x, z, opt]),
    /** Go up to the thing whose label matches, look at it, and press (or hold) E. opt as walk, and {press: false} only to look. */
    use: (label, opt = {}) => page.evaluate(([l, f, o]) => BOT.use(new RegExp(l, f), o), [label.source, label.flags, opt]),
    /** Turn, at the speed people turn, until {x, y, z} is in the middle of the picture. */
    face: (x, y, z) => page.evaluate(([x, y, z]) => BOT.face({ x, y, z }), [x, y, z]),
    /** Let the chapter leave for chapter n, and wait for it to begin. */
    async next(n, secs = 30) {
      if (await h.run(secs, 'G.over') < 0) throw new Error(`still in chapter ${n - 1} ${secs} s later`);
      await page.waitForFunction(n => G.chapter === n && !G.over, n, { timeout: 20000 });
    },
    async shot(name) {
      await page.evaluate(() => { G.tick(1 / 60); G.view.render(); });
      await page.screenshot({ path: `${shots}${name}.png` });
      return `${shots}${name}.png`;
    },
    async close() { await browser.close(); srv.close(); },
  };
  return h;
}

// Lives in the page. A player with no imagination: it follows the path the actors would, and only touches the controls.
function bot() {
  const wrap = a => Math.atan2(Math.sin(a), Math.cos(a)), dt = 1 / 30, { player: p, input: I } = G, flat = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);
  const far = u => Math.hypot(flat(u.at, p.pos), u.at.y - p.pos.y - 1);      // there may be a door just like it on the floor above
  const where = () => `at ${p.pos.toArray().map(v => v.toFixed(2))}, chapter ${G.chapter}, t ${G.time.toFixed(1)}`;
  const label = u => (typeof u.label === 'function' ? u.label() : u.label) ?? '';
  const turn = (yaw, pitch) => { const a = wrap(yaw - p.yaw), b = pitch - p.pitch, k = dt * 5; p.yaw += Math.max(-k, Math.min(k, a)); p.pitch += Math.max(-k, Math.min(k, b)); return Math.abs(a) + Math.abs(b); };
  const aim = at => { const e = G.view.cam.position, x = at.x - e.x, y = at.y - e.y, z = at.z - e.z; return turn(Math.atan2(-x, -z), Math.max(-1.4, Math.min(1.35, Math.atan2(y, Math.hypot(x, z))))); };
  window.BOT = {
    walk(x, z, { secs = 40, near = 0.35, run = false, crouch = false, straight = false, until = 'false', done } = {}) {
      const stop = done ?? new Function('return ' + until), to = { x, z }, keys = [run && 'ShiftLeft', crouch && 'KeyC'].filter(Boolean);
      let pts = null, at = -1;
      keys.forEach(k => I.down.add(k));
      try {
        for (let t = 0; t < secs; t += dt) {
          if (stop() || flat(p.pos, to) < near) return +t.toFixed(2);
          if (G.over || G.dying) throw new Error('the call ended on the way to ' + [x, z] + ', ' + where());
          if (straight) pts = [to]; else if (!pts || t - at > 0.7) { pts = G.level.path({ x: p.pos.x, y: p.pos.y, z: p.pos.z }, to); at = t; if (!pts) throw new Error('no way to ' + [x, z] + ', ' + where()); }
          while (pts.length > 1 && flat(p.pos, pts[0]) < 0.25) pts.shift();
          const off = turn(Math.atan2(p.pos.x - pts[0].x, p.pos.z - pts[0].z), 0);
          if (off < 0.7) I.down.add('KeyW'); else I.down.delete('KeyW');
          G.tick(dt);
        }
        throw new Error('could not reach ' + [x, z] + ` in ${secs} s, ` + where());
      } finally { ['KeyW', ...keys].forEach(k => I.down.delete(k)); }
    },
    face(at, secs = 4) { for (let t = 0; t < secs; t += dt) { if (aim(at) < 0.02) return; G.tick(dt); } },
    use(want, { secs = 40, press = true, ...o } = {}) {
      const find = () => G.level.usables.filter(u => u.on && (!u.when || u.when()) && want.test(label(u))).sort((a, b) => far(a) - far(b))[0];
      let u = find();
      for (let t = 0; !u && t < secs; t += dt) { G.tick(dt); u = find(); }
      if (!u) throw new Error('nothing to use called ' + want + ', only: ' + G.level.usables.filter(q => q.on && (!q.when || q.when())).map(label) + '. ' + where());
      for (const near of [u.dist * 0.8, 0.9, 0.6, 0.4]) {
        if (flat(p.pos, u.at) > near) try { this.walk(u.at.x, u.at.z, { secs, ...o, near, done: () => p.focus === u }); } catch (e) { if (G.over || G.dying) throw e; }
        for (let t = 0; t < 2.5 && p.focus !== u; t += dt) { aim(u.at); G.tick(dt); }
        if (p.focus === u) break;
      }
      if (p.focus !== u) throw new Error(`cannot get at "${label(u)}" (looking at ${p.focus ? '"' + label(p.focus) + '"' : 'nothing'}), ` + where());
      if (!press) return;
      I.edge.add('KeyE'); I.down.add('KeyE');
      for (let t = 0; t < (u.hold ?? 0) + 0.07; t += dt) { aim(u.at); G.tick(dt); }
      I.down.delete('KeyE');
      G.tick(dt);
    },
  };
}
