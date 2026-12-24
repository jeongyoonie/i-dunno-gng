// Opens a page of this project in headless Chromium, serving CDN imports from node_modules so no network is needed.
import { createRequire } from 'node:module';
import { readFile } from 'node:fs/promises';
import { extname, join } from 'node:path';
const { chromium } = createRequire('/opt/node22/lib/node_modules/')('playwright');
const root = new URL('..', import.meta.url).pathname;
const type = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.woff2': 'font/woff2', '.woff': 'font/woff', '.mp3': 'audio/mpeg' };
export async function open(path, size = [1600, 900]) {
  const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const page = await browser.newPage({ viewport: { width: size[0], height: size[1] } });
  page.on('console', m => ['error', 'warning'].includes(m.type()) && !/GPU stall|GL Driver/.test(m.text()) && console.error('[page]', m.text().slice(0, 1500)));
  page.on('pageerror', e => { console.error('[pageerror]', e.stack); process.exit(1); });
  await page.route('**/*', async r => {
    const u = new URL(r.request().url());
    const file = u.hostname === 'cdn.jsdelivr.net' ? 'node_modules/' + u.pathname.replace(/^\/npm\//, '').replace(/@[\d.]+(?=\/)/, '') : '.' + u.pathname;
    try { await r.fulfill({ body: await readFile(join(root, file)), contentType: type[extname(file)] || 'application/octet-stream' }); }
    catch { await r.fulfill({ status: 404, body: '' }); }
  });
  await page.goto('http://app.local/' + path);
  return { browser, page };
}
