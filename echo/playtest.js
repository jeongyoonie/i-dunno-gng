// Plays the real game with real key presses.
// Run: node echo/playtest.js [screenshot folder]
// The four parts (levels 1-3 and phone) run at the same time, each in its own window.
const {chromium} = require('playwright');
const assert = require('assert');
const shots = process.argv[2];

async function run(browser, part) {
  const page = await (await browser.newContext({viewport:{width:1000, height:760}})).newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto('file://' + __dirname + '/index.html');
  const state = () => page.evaluate(() => echoState());

  // Walk through tile centres, one axis at a time.
  async function walk(...points) {
    for (const [tx, ty] of points) for (const axis of ['x', 'y']) {
      const goal = (axis === 'x' ? tx : ty) + .5;
      const s = await state();
      if (Math.abs(s[axis]-goal) < .15) continue;
      const key = axis === 'x' ? (goal > s.x ? 'ArrowRight' : 'ArrowLeft') : (goal > s.y ? 'ArrowDown' : 'ArrowUp');
      await page.keyboard.down(key);
      const end = await page.waitForFunction(([a, g, up]) => {
        const s = echoState();
        return s.mode !== 'play' && s.mode !== 'ready' || (up ? s[a] >= g-.08 : s[a] <= g+.08);
      }, [axis, goal, goal > s[axis]], {timeout:4000}).then(() => true, () => false);
      await page.keyboard.up(key);
      if (!end) return false;
      if ((await state()).mode === 'won') return true;
    }
    return true;
  }
  async function rewind() {
    const n = (await state()).echoes;
    await page.keyboard.press('Space');
    await page.waitForFunction(n => echoState().echoes === n+1 && echoState().mode === 'ready', n);
  }
  const won = async n => { const s = await state(); assert.equal(s.mode, 'won', JSON.stringify(s)); console.log('ok  level', n, 'solved'); };
  const shot = name => shots && page.screenshot({path:`${shots}/${name}.png`});

  const pick = n => page.locator('#levels button').nth(n-1).click();

  if (part === 1) {
  // Level 1: door blocks you alone, time-out makes an echo, bumping is a paradox.
  await shot('level1');
  assert.equal(await walk([6,4],[8,4]), false); console.log('ok  closed door blocks');
  await page.keyboard.press('r');
  await walk([2,3]);
  await page.waitForFunction(() => echoState().echoes === 1 && echoState().mode === 'ready', null, {timeout:15000});
  console.log('ok  running out of time makes an echo');
  await walk([5,6],[5,3]);
  await page.keyboard.down('ArrowLeft');
  await page.waitForFunction(() => echoState().hint.startsWith('Paradox'), null, {timeout:4000});
  await page.keyboard.up('ArrowLeft'); console.log('ok  bumping into yourself fails');
  await page.keyboard.press('z'); assert.equal((await state()).echoes, 0); console.log('ok  undo');
  await walk([2,3]); await rewind();
  await walk([5,6],[5,4],[12,4]); await won(1);
  await shot('clear');
  await page.keyboard.press('Enter');
  assert.equal((await state()).level, 1); console.log('ok  next level button');
  }

  if (part === 2) {
  await pick(2);
  await walk([2,2]); await rewind();
  await walk([4,7],[4,4],[8,4],[8,6]); await rewind();
  await walk([3,7]); await page.waitForTimeout(1500); // let echo 2 go first
  await walk([3,4],[12,4]); await won(2);
  }

  if (part === 3) {
  await pick(3);
  await walk([1,4],[2,4],[2,1]); await rewind();
  await walk([4,7]); await rewind();
  await walk([1,4],[8,4]);
  await page.keyboard.down('ArrowRight');
  await page.waitForFunction(() => echoState().hint.startsWith('Zapped'), null, {timeout:4000});
  await page.keyboard.up('ArrowRight'); console.log('ok  laser is deadly');
  await walk([1,4],[6,4],[6,7],[9,7]); await rewind();
  await walk([1,6]); await page.waitForTimeout(1500); // let echo 3 go first
  await walk([1,4],[8,4]); await shot('level3');
  await walk([12,3]); await won(3);
  await shot('end');
  }

  if (part === 4) {
  await page.setViewportSize({width:375, height:700});
  await pick(2);
  await shot('phone');
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  const b = await page.locator('#board').boundingBox();
  const x0 = (await state()).x;
  await page.mouse.move(b.x+100, b.y+100); await page.mouse.down(); await page.mouse.move(b.x+150, b.y+100);
  await page.waitForFunction(x => echoState().x > x+.5, x0); await page.mouse.up();
  console.log('ok  drag controls, phone width');
  }
  assert.deepEqual(errors, []);
}

(async () => {
  const browser = await chromium.launch();
  const results = await Promise.allSettled([1, 2, 3, 4].map(p => run(browser, p)));
  await browser.close();
  const bad = results.filter(r => r.status === 'rejected');
  if (bad.length) throw bad.map(b => b.reason);
  console.log('All parts passed');
})().catch(e => { console.error('FAILED', e); process.exit(1); });
