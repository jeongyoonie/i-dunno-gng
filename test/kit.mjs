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
  await page.evaluate(l => { G.manual = true; G.quick = true; G.settings.lines = l; G.apply(); }, lines);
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
    async shot(name) {
      await page.evaluate(() => { G.tick(1 / 60); G.view.render(); });
      await page.screenshot({ path: `${shots}${name}.png` });
      return `${shots}${name}.png`;
    },
    async close() { await browser.close(); srv.close(); },
  };
  return h;
}
