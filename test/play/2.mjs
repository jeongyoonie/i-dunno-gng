// Chapter 2 as somebody plays it the first time, from the ninth floor to the gate.
const F = -2.8, held = "G.level.actors.find(a => a.name === 'held')";

export default async (h, { shots } = {}) => {
  const pic = n => shots && h.shot('2_' + n), is = js => h.js(c => new Function('return ' + c)(), js);
  const stair = async (pts, until) => { for (const [x, z] of pts) await h.walk(x, z, { straight: true, near: 0.25, until }); };
  // the ninth floor, and down
  await h.run(10, '!G.player.frozen && G.view.fx.fade < 0.02');
  await pic('nine');
  await h.walk(0.6, -21.2);
  await h.use(/Open the door/);
  await h.run(1);
  await h.walk(0.6, -22.7, { straight: true });
  const dark = "G.save.cp === 'dark'";
  for (let lap = 1, told = false; !(await is(dark)); lap++) {
    if (lap > 12) throw Error('the stairs never end');
    await stair([[-0.5, -23.2], [-0.5, -26.4], [1.7, -26.4], [1.7, -23.2]], dark);
    await pic('lap_' + lap);
    if (!told && await is("G.asking || G.lines.some(l => l.id === 'op_2_floor')")) { told = true; await h.reply(0); }
    else await h.run(2, dark);
  }
  // the dark: she says down
  await h.run(5);
  await h.face(0.6, -8, -24.8);
  await pic('dark');
  await stair([[1.7, -23.2], [1.7, -26.4], [-0.5, -26.4], [-0.5, -23.2], [0.6, -22.7]], "G.save.cp === 'five'");
  if (await h.run(5, "G.save.cp === 'five'") < 0) throw Error('no way out of the dark');
  await h.run(2);
  await pic('five');
  // the fifth floor
  await h.walk(0.6, -22.7, { straight: true });
  await h.use(/Open the door/);
  await h.run(1);
  await h.walk(0.6, -20);
  await h.face(0.6, F + 1.2, 0);
  await pic('corridor');
  await h.walk(0.6, -6.6);
  await pic('neighbours');
  await h.walk(0.6, -1.1);
  await h.use(/Open the door|padlock/);
  // 54: through the bathroom
  await h.walk(0.8, -12);
  await h.walk(2.9, -11.7);
  await h.key('KeyC');
  await h.use(/Open the door/);
  await h.run(1);
  await h.walk(3, -10.3);
  await h.use(/Draw the curtain/);
  await h.run(0.6);
  await pic('curtain');
  await h.key('Space');
  await h.walk(3.6, -9.1, { straight: true, near: 0.12 });
  await h.walk(3.6, -7.9, { straight: true, near: 0.12 });
  await h.key('Space', false);
  await h.key('KeyC', false);
  // 52
  await h.walk(2.75, -7.1);
  await h.use(/Open the door/);
  await h.run(1);
  await h.use(/Take the hammer/);
  await h.use(/Answer the phone/, { secs: 60 });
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
