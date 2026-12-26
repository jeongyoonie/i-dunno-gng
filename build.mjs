// node build.mjs → dist/stay-on-the-line.html (one file, double-click it) and dist/web/ (index.html + game.bin)
import { build } from 'esbuild';
import { readFileSync, writeFileSync, mkdirSync, readdirSync, existsSync } from 'node:fs';

const root = new URL('.', import.meta.url).pathname, at = p => root + p, font = (f, w) => readFileSync(at(`node_modules/@fontsource/${f}/files/${f}-latin-${w}-normal.woff2`)).toString('base64');
const ABOUT = 'Stay on the line is a first-person horror story game for the browser, about an hour long. An emergency operator rings you at 03:06 and talks you out of a tower block while someone goes from door to door, listening. For players of Cry of Fear, Silent Hill and Manhunt. Headphones recommended; contains violence and flashing light.';

const files = (existsSync(at('assets')) ? readdirSync(at('assets'), { recursive: true }) : []).map(String).filter(f => /\.(webp|json|mp3|glb)$/.test(f)).sort();
const index = {}, parts = [];
let n = 0;
for (const f of files) { const b = readFileSync(at('assets/' + f)); index[f.replaceAll('\\', '/')] = [n, b.length]; parts.push(b); n += b.length; }
const head = Buffer.from(JSON.stringify(index)), len = Buffer.alloc(4);
len.writeUInt32LE(head.length);
const pack = Buffer.concat([len, head, ...parts]);

const js = (await build({ entryPoints: [at('src/main.js')], bundle: true, format: 'esm', minify: !process.argv.includes('--dev'), target: 'es2022', define: { DEV: String(process.argv.includes('--dev')) }, write: false, logLevel: 'warning' })).outputFiles[0].text.replaceAll('</script', '<\\/script');
const css = [['Barlow', 'barlow-semi-condensed', [400, 500, 600]], ['Plex Mono', 'ibm-plex-mono', [400, 500]]].flatMap(([name, f, ws]) => ws.map(w => `@font-face{font-family:'${name}';font-weight:${w};src:url(data:font/woff2;base64,${font(f, w)}) format('woff2')}`)).join('') + readFileSync(at('src/style.css'), 'utf8');
const page = packTag => { const v = { BYTES: pack.length, ABOUT, CSS: css, JS: js, PACK: packTag }; return readFileSync(at('src/index.html'), 'utf8').replace(/%(BYTES|ABOUT|CSS|JS|PACK)%/g, (_, k) => v[k]); };

mkdirSync(at('dist/web'), { recursive: true });
writeFileSync(at('dist/web/game.bin'), pack);
writeFileSync(at('dist/web/index.html'), page(''));
writeFileSync(at('dist/stay-on-the-line.html'), page(`<script type="text/plain" id="pack">${pack.toString('base64')}</script>`));
console.log(`${files.length} assets, ${(pack.length / 1e6).toFixed(1)} MB; code ${(js.length / 1e3).toFixed(0)} kB`);
