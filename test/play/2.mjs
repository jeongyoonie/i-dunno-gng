// Chapter 2 as somebody plays it the first time, from the phone call to the gate.
// shortcut: begins in flat 52 with the hammer in hand. Still to be walked: the stairs, the dark, flat 54 and the hole in its wall.
const F = -2.8, held = "G.level.actors.find(a => a.name === 'held')";

export default async (h, { shots } = {}) => {
  const pic = n => shots && h.shot('2_' + n), is = js => h.js(c => new Function('return ' + c)(), js);
  await h.go(2, 'hammer', { flags: { hammer: true } });
  // Leah talks; whoever is first in the queue comes for the phone
  await h.run(40, `${held}.queue`);
  await h.run(9);
  await pic('shadow');
  await h.run(40, `!${held}.queue`);
  for (let i = 0; i < 45 && !(await is(`${held}.dead`)); i++) {
    await h.js(() => { BOT.face(G.level.actors.find(a => a.name === 'held').headAt); });
    await h.press('Mouse0');
    if (i === 3) await pic('fight');
    await h.run(0.8);
  }
  if (!(await is(`${held}.dead`))) throw Error('the held is still up');
  await h.run(60, 'G.asking');
  await h.reply(0);
  await h.run(20, 'G.phone.eta != null');
  // out by the front door, and to the far end
  await h.walk(2.35, -5.3);
  await h.use(/Unlock the door/);
  await h.use(/Open the door/);
  await h.run(1);
  await h.walk(0.6, -1.1);
  await h.face(0.4, F + 1.2, -0.1);
  for (let i = 0; i < 2; i++) { await h.use(/padlock/); await h.run(1.5); }
  await h.use(/Open the door/);
  await h.run(1.2);
  await h.walk(0.85, 1.55);
  for (const [wheel, n] of [['First', 3], ['Second', 1], ['Third', 7]]) for (let i = 0; i < n; i++) { await h.use(new RegExp(wheel)); await h.run(0.2); }
  await h.run(1.5);
  await pic('safe');
  await h.use(/Take the keys/);
  // the peel
  await h.run(3.5);
  await pic('peel');
  await h.walk(0.6, -12.6, { run: true, near: 0.6 });
  await h.run(0.3);
  await pic('door');
  await h.walk(0.6, -22.95, { run: true });
  await h.face(-0.45, F + 1.05, -24);
  await h.key('KeyE', true);
  await h.run(2.5);
  await pic('gate');
  await h.run(3);
  await h.key('KeyE', false);
  await h.walk(-0.5, -26.4, { straight: true, near: 0.5 });
  await h.next(3);
};
