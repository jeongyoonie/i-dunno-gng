// node tools/render.mjs [--w 1920] [--h 1080] [--jobs 3] [--out out/mute-city.mp4] [--check]
// Shots are independent, so they are rendered in parallel browsers and stitched afterwards.
import { spawn, spawnSync } from 'node:child_process';
import { mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { parseArgs } from 'node:util';
import assert from 'node:assert';
import { open } from './browser.mjs';
const { values: a } = parseArgs({ options: { w: { type: 'string', default: '1920' }, h: { type: 'string', default: '1080' }, jobs: { type: 'string', default: '3' }, out: { type: 'string', default: 'out/mute-city.mp4' }, shots: { type: 'string' }, check: { type: 'boolean' } } });
const boot = async (w, h) => { const b = await open(`index.html?w=${w}&h=${h}`, [320, 180]); await b.page.waitForFunction('window.film', null, { timeout: 120000 }); return b; };

if (a.check) {   // every shot renders a non-blank frame without errors, and the timeline adds up
  const { browser, page } = await boot(320, 180);
  const r = await page.evaluate(() => { const c = document.createElement('canvas'); c.width = 320; c.height = 180; const g = c.getContext('2d', { willReadFrequently: true });
    return film.list.map(s => { film.seek(s.start + (s.frames >> 1)); g.drawImage(film.renderer.domElement, 0, 0); const p = g.getImageData(0, 60, 320, 60).data; let lo = 255, hi = 0; for (let i = 0; i < p.length; i += 4) { lo = Math.min(lo, p[i + 1]); hi = Math.max(hi, p[i + 1]); } return [s.id, s.start, s.frames, hi - lo]; }); });
  let at = 0; for (const [id, start, frames, range] of r) { assert.equal(start, at); at += frames; assert(range > 40, `${id} looks blank (${range})`); }
  console.log(`ok: ${r.length} shots, ${at} frames`); await browser.close(); process.exit(0);
}

const tmp = 'out/tmp'; rmSync(tmp, { recursive: true, force: true }); mkdirSync(tmp, { recursive: true });
const run = (c, args) => { const r = spawnSync(c, args, { stdio: ['ignore', 'inherit', 'inherit'] }); if (r.status) throw new Error(c + ' failed'); };
const first = await boot(a.w, a.h), { list, fps } = await first.page.evaluate(() => ({ list: film.list, fps: film.fps }));
const want = list.filter(s => !a.shots || a.shots.split(',').includes(s.id)), queue = [...want].sort((x, y) => y.frames - x.frames), t0 = Date.now(); let done = 0;
const total = want.reduce((n, s) => n + s.frames, 0);
async function worker(b) {
  for (let s; (s = queue.shift());) {
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', fps, '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p', `${tmp}/${s.id}.mp4`], { stdio: ['pipe', 'inherit', 'inherit'] });
    await b.page.evaluate(() => film.reset());
    for (let f = s.start; f < s.start + s.frames; f++) {
      const j = await b.page.evaluate(n => { film.draw(n, 1 / film.fps); return film.renderer.domElement.toDataURL('image/jpeg', .97).slice(23); }, f);
      if (!ff.stdin.write(Buffer.from(j, 'base64'))) await new Promise(r => ff.stdin.once('drain', r));
      if (++done % 100 === 0) console.log(`${done}/${total} frames, ${((Date.now() - t0) / done).toFixed(0)} ms each`);
    }
    ff.stdin.end(); const code = await new Promise(r => ff.on('close', r)); if (code) throw new Error('ffmpeg failed on ' + s.id);
  }
  await b.browser.close();
}
await Promise.all([first, ...await Promise.all(Array.from({ length: a.jobs - 1 }, () => boot(a.w, a.h)))].map(worker));
writeFileSync(`${tmp}/list.txt`, want.map(s => `file '${s.id}.mp4'\n`).join(''));
const args = ['-y', '-loglevel', 'error', '-f', 'concat', '-i', `${tmp}/list.txt`];
if (!a.shots) { run('python3', ['tools/audio.py', `${tmp}/a.wav`]); args.push('-i', `${tmp}/a.wav`, '-c:a', 'aac', '-b:a', '256k'); }
run('ffmpeg', [...args, '-c:v', 'libx264', '-preset', 'slow', '-crf', '19', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', a.out]);
console.log(a.out, `${((Date.now() - t0) / 1000).toFixed(0)} s`);
