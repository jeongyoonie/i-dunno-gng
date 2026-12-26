// Plays the built game on foot, as somebody would.   node test/play.mjs [chapter …] [--shots] [--units=0|1|3] [--ending=unit31|nfa|stay|caller]
// No chapters: from the first ring to the end, once for each ending. test/play/N.mjs knows how to get through chapter N.
import { existsSync } from 'node:fs';
import { open } from './kit.mjs';

const opt = k => process.argv.find(a => a.startsWith(`--${k}=`))?.split('=')[1];
const only = process.argv.slice(2).filter(a => /^\d$/.test(a)).map(Number), shots = process.argv.includes('--shots');
const part = n => import(`./play/${n}.mjs`).then(m => m.default);
const ENDINGS = { unit31: { units: 1 }, nfa: { units: 1 }, stay: { units: 3 }, caller: { units: 0 } };
const ending = opt('ending') ?? 'caller', units = +(opt('units') ?? (ending === 'stay' ? 3 : 1));
let failed = 0;

async function call(name, chapters, o) {
  const h = await open({ lines: shots ? 360 : 90, ...(shots ? {} : { width: 320, height: 180 }) }), t0 = Date.now();
  let at = chapters[0];
  try {
    await h.go(at, 'start', chapters[0] === 1 ? {} : { flags: { hammer: at > 2, leah: at > 2 }, stats: { units: at > 4 ? o.units : 0 } });
    for (at of chapters) {
      await h.js(n => { G.chapters[n + 1] ??= G.chapters[0]; }, at);      // a chapter that is not written yet: the lab stands in
      await (await part(at))(h, { shots, ...o });
    }
    if (chapters.includes(6) && !await h.js(id => G.endings.includes(id), o.ending)) throw new Error('the game never got to this ending');
    if (h.bad.length) throw new Error(h.bad.join('\n'));
    console.log(`ok    ${name}  (${Math.round(await h.js(() => G.stats.time) / 60)} min played in ${Math.round((Date.now() - t0) / 1000)} s)`);
  } catch (e) {
    failed++;
    console.log(`FAIL  ${name}, chapter ${at}: ${e.message}\n      seen in ${await h.shot(`fail_${at}`)}\n${h.bad.join('\n')}`);
  }
  await h.close();
}

if (only.length) await call('chapter ' + only, only, { units, ending });
else await Promise.all(Object.entries(ENDINGS).map(([ending, o]) => call(ending, [1, 2, 3, 4, 5, 6].filter(n => existsSync(new URL(`./play/${n}.mjs`, import.meta.url))), { ending, ...o })));
process.exit(failed ? 1 : 0);
