// Chapter 4 as somebody plays it who is careful. o.units: how many people they stand down on the way, 0, 1 or 3.
export default async (h, { shots, units = 1 } = {}) => {
  const pic = n => shots && h.shot('4_' + n), is = js => h.js(c => new Function('return ' + c)(), js);
  // the vehicles
  await h.run(3);
  await pic('underpass');
  await h.run(20, "G.lines.some(l => l.id === 'op_4_booth')");
  await h.walk(-1, 12.4);
  await pic('vehicles');
  if (!units) { await h.use(/Read the screen/); await h.run(0.5); await h.press('KeyE'); await h.use(/Take the pass/); await pic('cab'); }
  // the booth
  await h.walk(4.2, 2.3);
  await h.run(2, "G.save.cp === 'booth'");
  await pic('booth');
  await h.use(/Look closer at 6/);
  await h.run(1.2);
  await pic('code');
  await h.press('KeyA');
  await h.run(1.5);
  await pic('camera_5');
  for (let i = 1; i < 4; i++) {
    await h.press('KeyE');
    await h.face(5.7, 1.5, 3.6);
    await h.run(0.8);
    if (i === 1) await pic('nobody');
    await h.use(/Look closer at 5/);
    await h.run(1.6);
    await pic('company_' + i);
  }
  await h.press('KeyE');
  for (const k of '1711') await h.use(new RegExp(`Press ${k}$`));
  await h.use(/Unwind the cord/);
  if (!await is("G.save.cp === 'arena'")) throw Error('the code does not open the door');
  if (await is('G.player.light')) await h.press('KeyF');
};
